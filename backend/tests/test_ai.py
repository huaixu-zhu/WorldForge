"""AI 地图助手测试：工具执行、破坏性确认、操作记录与错误校验。"""

import json

from fastapi.testclient import TestClient

from app.services import ai_service
from app.services.map_storage import decode_map_document
from app.services.map_tools import execute_tool


def create_project(client: TestClient, name: str = "AI 测试", width: int = 64, height: int = 64) -> dict:
    response = client.post(
        "/api/v1/projects",
        json={"name": name, "description": "AI 测试项目", "width": width, "height": height},
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def decode_document(payload: dict) -> dict:
    document = decode_map_document(json.dumps(payload))
    document["cells"] = list(document["cells"])
    return document


def get_document(client: TestClient, map_id: str) -> dict:
    response = client.get(f"/api/v1/maps/{map_id}")
    assert response.status_code == 200
    return decode_document(response.json()["data"]["map_data"])


def tool_call(call_id: str, name: str, arguments: dict) -> dict:
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }
        ],
    }


def fake_model(responses):
    calls = {"count": 0}

    async def _fake(messages, tools):
        index = min(calls["count"], len(responses) - 1)
        calls["count"] += 1
        return responses[index]

    return _fake


def test_ai_status_hides_key(client: TestClient):
    response = client.get("/api/v1/ai/status")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["provider"] == "deepseek"
    assert "configured" in data
    assert "api_key" not in data


def test_ai_chat_query_map(client: TestClient, monkeypatch):
    project = create_project(client)
    document = get_document(client, project["map_id"])
    monkeypatch.setattr(
        ai_service,
        "_request_model",
        fake_model(
            [
                tool_call("call-query", "query_map", {}),
                {"role": "assistant", "content": "当前地图是 64×64，湖泊数量为 0。"},
            ]
        ),
    )

    response = client.post(
        "/api/v1/ai/chat",
        json={"map_id": project["map_id"], "message": "当前地图有多少座湖泊？", "map_data": document},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert "湖泊" in data["message"]
    assert data["map_data"] is None
    assert data["operations"][0]["name"] == "query_map"
    assert data["operations"][0]["status"] == "success"

    logs = client.get(f"/api/v1/maps/{project['map_id']}/ai/operations").json()["data"]
    assert any(item["tool_name"] == "query_map" for item in logs)


def test_ai_chat_modify_terrain_applies_tool(client: TestClient, monkeypatch):
    project = create_project(client)
    document = get_document(client, project["map_id"])
    assert all(cell["terrain"] != "land_mountain_mid" for cell in document["cells"])

    monkeypatch.setattr(
        ai_service,
        "_request_model",
        fake_model(
            [
                tool_call(
                    "call-modify",
                    "modify_terrain",
                    {"region": "north", "terrain": "land_mountain_mid", "operation": "replace"},
                ),
                {"role": "assistant", "content": "已将北部区域改为山地。"},
            ]
        ),
    )

    response = client.post(
        "/api/v1/ai/chat",
        json={"map_id": project["map_id"], "message": "把北方改成山地", "map_data": document},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["map_data"] is not None
    applied = decode_document(data["map_data"])
    assert sum(1 for cell in applied["cells"] if cell["terrain"] == "land_mountain_mid") > 0
    assert data["operations"][0]["changed"] is True

    # AI 工具不直接写数据库，需要编辑器保存后才持久化
    assert all(cell["terrain"] != "land_mountain_mid" for cell in get_document(client, project["map_id"])["cells"])


def test_ai_extend_mountains_westward_tool():
    from app.services.documents import build_generated_document

    document = decode_document(
        build_generated_document(
            map_id="map-extend",
            name="延伸测试",
            width=128,
            height=128,
            seed=202601,
            parameters={"mountain_density": 0.35, "north_terrain": "land_mountain_mid"},
        )
    )
    before = sum(1 for cell in document["cells"] if cell["terrain"] == "land_mountain_mid")
    outcome = execute_tool(
        "modify_terrain",
        {
            "region": "west",
            "terrain": "land_mountain_mid",
            "operation": "extend",
            "source_terrain": "land_mountain_mid",
            "strength": 0.9,
        },
        document,
    )
    after = sum(1 for cell in outcome.document["cells"] if cell["terrain"] == "land_mountain_mid")
    assert outcome.changed is True
    assert after > before


def test_ai_generate_requires_confirmation_then_executes(client: TestClient, monkeypatch):
    project = create_project(client)
    document = get_document(client, project["map_id"])
    action = {"width": 96, "height": 64, "seed": 7788, "lake_count": 3}
    monkeypatch.setattr(
        ai_service,
        "_request_model",
        fake_model([tool_call("call-gen", "generate_map", action)]),
    )

    response = client.post(
        "/api/v1/ai/chat",
        json={"map_id": project["map_id"], "message": "重新生成一张地图", "map_data": document},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["requires_confirmation"] is True
    assert data["pending_actions"][0]["name"] == "generate_map"
    assert data["map_data"] is None
    assert get_document(client, project["map_id"]) == document

    confirmed = client.post(
        "/api/v1/ai/execute",
        json={
            "map_id": project["map_id"],
            "message": "重新生成一张地图",
            "actions": [{"name": "generate_map", "arguments": action}],
            "map_data": document,
        },
    )
    assert confirmed.status_code == 200, confirmed.text
    confirmed_data = confirmed.json()["data"]
    assert confirmed_data["map_data"]["width"] == 96
    assert confirmed_data["map_data"]["height"] == 64
    assert any(item["tool_name"] == "generate_map" for item in client.get(
        f"/api/v1/maps/{project['map_id']}/ai/operations"
    ).json()["data"])


def test_ai_invalid_tool_arguments_fail_gracefully(client: TestClient, monkeypatch):
    project = create_project(client)
    document = get_document(client, project["map_id"])
    monkeypatch.setattr(
        ai_service,
        "_request_model",
        fake_model(
            [
                tool_call(
                    "call-bad",
                    "modify_terrain",
                    {"region": "north", "terrain": "lava"},
                ),
                {"role": "assistant", "content": "修改失败，地形参数不合法。"},
            ]
        ),
    )

    response = client.post(
        "/api/v1/ai/chat",
        json={"map_id": project["map_id"], "message": "把北方变成熔岩", "map_data": document},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["map_data"] is None
    assert data["operations"][0]["status"] == "failed"
    logs = client.get(f"/api/v1/maps/{project['map_id']}/ai/operations").json()["data"]
    assert logs[0]["status"] == "failed"


def test_ai_rejects_confirming_non_destructive_action(client: TestClient):
    project = create_project(client)
    document = get_document(client, project["map_id"])
    response = client.post(
        "/api/v1/ai/execute",
        json={
            "map_id": project["map_id"],
            "actions": [{"name": "modify_terrain", "arguments": {"region": "north", "terrain": "land_forest_mixed"}}],
            "map_data": document,
        },
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "AI_ACTION_NOT_CONFIRMABLE"
