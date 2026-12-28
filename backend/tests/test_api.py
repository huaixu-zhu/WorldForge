"""第六阶段 API 测试：项目 CRUD、地图保存/加载、校验与数据一致性。"""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.core.config import DATABASE_PATH
from app.main import app
from app.services.map_storage import decode_map_document


def create_project(client: TestClient, name: str = "测试大陆", width: int = 64, height: int = 64) -> dict:
    response = client.post(
        "/api/v1/projects",
        json={"name": name, "description": "测试项目", "width": width, "height": height},
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def decode_document(payload: dict) -> dict:
    """GET/生成接口返回紧凑栅格，测试断言统一还原为逐格列表。"""
    document = decode_map_document(json.dumps(payload))
    document["cells"] = list(document["cells"])
    return document


def get_map(client: TestClient, map_id: str) -> dict:
    response = client.get(f"/api/v1/maps/{map_id}")
    assert response.status_code == 200, response.text
    payload = response.json()["data"]
    payload["map_data"] = decode_document(payload["map_data"])
    return payload


def save_map(client: TestClient, map_id: str, document: dict):
    return client.put(f"/api/v1/maps/{map_id}", json={"map_data": document})


def assert_cells_equal(left: list, right: list, tolerance: float = 1e-6) -> None:
    assert len(left) == len(right)
    for index, (a, b) in enumerate(zip(left, right)):
        assert a["terrain"] == b["terrain"], f"第 {index} 格地形不一致"
        assert abs(a["elevation"] - b["elevation"]) <= tolerance, f"第 {index} 格海拔不一致"
        assert abs(a["moisture"] - b["moisture"]) <= tolerance, f"第 {index} 格湿度不一致"


def test_health(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "ok"


def test_create_project_creates_blank_map(client: TestClient):
    project = create_project(client, name="北境大陆", width=64, height=96)
    assert project["name"] == "北境大陆"
    assert project["width"] == 64 and project["height"] == 96

    map_payload = get_map(client, project["map_id"])
    document = map_payload["map_data"]
    assert map_payload["project_id"] == project["id"]
    assert document["map_id"] == project["map_id"]
    assert document["name"] == "北境大陆"
    assert len(document["cells"]) == 64 * 96
    assert document["generation"]["mode"] == "blank"
    assert len(document["layers"]) >= 1
    assert all(cell["terrain"] == "land_flat_dry_farmland" for cell in document["cells"][:10])


def test_create_project_validation(client: TestClient):
    cases = [
        {"name": "", "width": 64, "height": 64},
        {"name": "超宽", "width": 32, "height": 64},
        {"name": "超高", "width": 64, "height": 2048},
        {"name": "x" * 81, "width": 64, "height": 64},
    ]
    for payload in cases:
        response = client.post("/api/v1/projects", json=payload)
        assert response.status_code == 422, payload
        body = response.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"


def test_project_list_pagination_and_ordering(client: TestClient):
    first = create_project(client, name="甲")
    second = create_project(client, name="乙")

    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute(
            "UPDATE projects SET updated_at = ? WHERE id = ?", ("2026-01-01T00:00:00Z", first["id"])
        )
        connection.execute(
            "UPDATE projects SET updated_at = ? WHERE id = ?", ("2026-02-01T00:00:00Z", second["id"])
        )

    response = client.get("/api/v1/projects")
    body = response.json()
    assert response.status_code == 200
    assert body["meta"] == {"total": 2, "limit": 50, "offset": 0}
    assert [item["id"] for item in body["data"]] == [second["id"], first["id"]]

    paged = client.get("/api/v1/projects", params={"limit": 1, "offset": 1}).json()
    assert paged["meta"] == {"total": 2, "limit": 1, "offset": 1}
    assert paged["data"][0]["id"] == first["id"]


def test_project_detail_update_delete(client: TestClient):
    project = create_project(client, name="旧名称")
    before_document = get_map(client, project["map_id"])["map_data"]

    updated = client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"name": "新名称", "description": "新的简介"},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["name"] == "新名称"

    after_document = get_map(client, project["map_id"])["map_data"]
    assert after_document["name"] == before_document["name"]

    deleted = client.delete(f"/api/v1/projects/{project['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/projects/{project['id']}").status_code == 404
    assert client.get(f"/api/v1/maps/{project['map_id']}").status_code == 404
    assert client.delete(f"/api/v1/projects/{project['id']}").status_code == 404


def test_copy_project_is_independent(client: TestClient):
    source = create_project(client, name="翡翠群岛")
    copy_response = client.post(f"/api/v1/projects/{source['id']}/copy", json={})
    assert copy_response.status_code == 201, copy_response.text
    copied = copy_response.json()["data"]

    assert copied["id"] != source["id"]
    assert copied["map_id"] != source["map_id"]
    assert copied["name"] == "翡翠群岛 副本"

    copied_document = get_map(client, copied["map_id"])["map_data"]
    source_document = get_map(client, source["map_id"])["map_data"]
    assert copied_document["map_id"] == copied["map_id"]
    assert copied_document["name"] == copied["name"]
    assert copied_document["width"] == source_document["width"]

    copied_document["cells"][0]["terrain"] = "land_mountain_mid"
    assert save_map(client, copied["map_id"], copied_document).status_code == 200
    assert get_map(client, source["map_id"])["map_data"]["cells"][0]["terrain"] == "land_flat_dry_farmland"


def test_generate_is_deterministic_and_not_persisted(client: TestClient):
    project = create_project(client, name="生成测试", width=128, height=128)
    before = get_map(client, project["map_id"])

    config = {"width": 128, "height": 128, "seed": 424242, "river_count": 3}
    first = client.post(f"/api/v1/maps/{project['map_id']}/generate", json=config)
    second = client.post(f"/api/v1/maps/{project['map_id']}/generate", json=config)
    assert first.status_code == 200, first.text
    assert second.status_code == 200
    assert first.json()["data"]["map_data"] == second.json()["data"]["map_data"]

    after = get_map(client, project["map_id"])
    assert after["updated_at"] == before["updated_at"]
    assert after["map_data"]["generation"]["mode"] == "blank"
    assert len(after["map_data"]["cells"]) == 128 * 128


def test_generate_blank_mode_and_save(client: TestClient):
    project = create_project(client, name="空白重置", width=96, height=96)
    response = client.post(
        f"/api/v1/maps/{project['map_id']}/generate",
        json={"width": 96, "height": 96, "mode": "blank"},
    )
    assert response.status_code == 200, response.text
    document = decode_document(response.json()["data"]["map_data"])
    assert document["generation"]["mode"] == "blank"
    assert len(document["cells"]) == 96 * 96
    assert all(cell["terrain"] == "land_flat_dry_farmland" for cell in document["cells"])

    assert save_map(client, project["map_id"], document).status_code == 200
    loaded = get_map(client, project["map_id"])["map_data"]
    assert loaded["generation"]["mode"] == "blank"
    assert loaded["width"] == 96 and loaded["height"] == 96


def test_save_load_roundtrip_and_compact_storage(client: TestClient):
    project = create_project(client, name="持久化测试", width=128, height=128)
    generated = client.post(
        f"/api/v1/maps/{project['map_id']}/generate",
        json={"width": 128, "height": 128, "seed": 202601},
    )
    document = decode_document(generated.json()["data"]["map_data"])

    document["name"] = "持久化测试"
    document["cells"][0] = {
        "elevation": 0.9123,
        "moisture": 0.4567,
        "terrain": "land_mountain_mid",
    }
    document["terrain_visibility"] = {"land.forest": False}
    for layer in document["layers"]:
        if layer["id"] == "layer-water":
            layer["visible"] = False
            layer["opacity"] = 0.55
    document["features"].append(
        {
            "id": "marker-test-1",
            "type": "marker",
            "name": "渡口",
            "layer_id": "layer-annotation",
            "geometry": {"type": "Point", "coordinates": [[12.0, 18.0]]},
            "properties": {"label": "渡口", "kind": "城市"},
        }
    )

    saved = save_map(client, project["map_id"], document)
    assert saved.status_code == 200, saved.text
    assert saved.json()["data"]["saved"] is True

    loaded = get_map(client, project["map_id"])
    saved_document = loaded["map_data"]
    assert_cells_equal(saved_document["cells"], document["cells"])
    assert saved_document["layers"] == document["layers"]
    assert saved_document["features"] == document["features"]
    assert saved_document["terrain_visibility"] == {"land.forest": False}
    assert saved_document["generation"]["seed"] == 202601

    with sqlite3.connect(DATABASE_PATH) as connection:
        raw = connection.execute(
            "SELECT map_data FROM maps WHERE id = ?", (project["map_id"],)
        ).fetchone()[0]
    naive_size = len(json.dumps(document, ensure_ascii=False))
    assert len(raw) < naive_size * 0.5, "紧凑存储应显著小于完整 JSON"
    assert '"raster"' in raw
    assert '"cells"' not in raw


@pytest.mark.parametrize(
    "mutate, expected_status, expected_code",
    [
        (lambda doc: doc["cells"].pop(), 422, "VALIDATION_ERROR"),
        (
            lambda doc: doc["cells"].__setitem__(
                0, {"elevation": 0.5, "moisture": 0.5, "terrain": "lava"}
            ),
            422,
            "VALIDATION_ERROR",
        ),
        (lambda doc: doc["layers"][1].__setitem__("id", doc["layers"][0]["id"]), 422, "VALIDATION_ERROR"),
        (
            lambda doc: doc["features"].append(
                {
                    "id": "bad",
                    "type": "marker",
                    "name": "越界",
                    "layer_id": "layer-annotation",
                    "geometry": {"type": "Point", "coordinates": [[999, 999]]},
                    "properties": {},
                }
            ),
            422,
            "VALIDATION_ERROR",
        ),
        (
            lambda doc: doc["features"].append(
                {
                    "id": "bad-layer",
                    "type": "marker",
                    "name": "图层不存在",
                    "layer_id": "missing-layer",
                    "geometry": {"type": "Point", "coordinates": [[1, 1]]},
                    "properties": {},
                }
            ),
            422,
            "VALIDATION_ERROR",
        ),
    ],
)
def test_save_rejects_invalid_documents(client: TestClient, mutate, expected_status, expected_code):
    project = create_project(client)
    document = get_map(client, project["map_id"])["map_data"]
    before = get_map(client, project["map_id"])["map_data"]
    mutate(document)

    response = save_map(client, project["map_id"], document)
    assert response.status_code == expected_status
    assert response.json()["error"]["code"] == expected_code
    assert get_map(client, project["map_id"])["map_data"] == before


def test_save_rejects_map_id_mismatch(client: TestClient):
    project = create_project(client)
    document = get_map(client, project["map_id"])["map_data"]
    document["map_id"] = "another-map-id"

    response = save_map(client, project["map_id"], document)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "MAP_ID_MISMATCH"


def test_export_json(client: TestClient):
    project = create_project(client, name="导出测试")
    response = client.get(f"/api/v1/maps/{project['map_id']}/export/json")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert "attachment" in response.headers["content-disposition"]
    exported = response.json()
    assert exported["map_id"] == project["map_id"]
    assert "raster" in exported
    assert len(decode_document(exported)["cells"]) == 64 * 64


def test_missing_resources_return_404(client: TestClient):
    project = create_project(client)
    document = get_map(client, project["map_id"])["map_data"]
    assert client.get("/api/v1/projects/not-exist").status_code == 404
    assert client.get("/api/v1/maps/not-exist").status_code == 404
    assert save_map(client, "not-exist", document).status_code == 404
    assert client.post("/api/v1/maps/not-exist/generate", json={}).status_code == 404
    assert client.get("/api/v1/maps/not-exist/export/json").status_code == 404


def test_reload_consistency_after_restart():
    with TestClient(app) as first_client:
        project = create_project(first_client, name="重启测试", width=128, height=128)
        document = decode_document(
            first_client.post(
                f"/api/v1/maps/{project['map_id']}/generate",
                json={"width": 128, "height": 128, "seed": 778899},
            ).json()["data"]["map_data"]
        )
        document["features"].append(
            {
                "id": "river-extra",
                "type": "river",
                "name": "新增河流",
                "layer_id": "layer-water",
                "geometry": {"type": "LineString", "coordinates": [[5, 5], [6, 6], [7, 7]]},
                "properties": {"width": 2},
            }
        )
        assert save_map(first_client, project["map_id"], document).status_code == 200

    with TestClient(app) as second_client:
        loaded = get_map(second_client, project["map_id"])
        assert_cells_equal(loaded["map_data"]["cells"], document["cells"])
        assert loaded["map_data"]["features"] == document["features"]
        assert loaded["width"] == 128 and loaded["height"] == 128


def test_import_exported_project_roundtrip(client: TestClient):
    source = create_project(client, name="导出源项目", width=96, height=96)
    document = decode_document(
        client.post(
            f"/api/v1/maps/{source['map_id']}/generate",
            json={"width": 96, "height": 96, "seed": 424242},
        ).json()["data"]["map_data"]
    )
    assert save_map(client, source["map_id"], document).status_code == 200

    exported = client.get(f"/api/v1/maps/{source['map_id']}/export/json").json()
    response = client.post(
        "/api/v1/projects/import",
        json={
            "name": "导入后的项目",
            "description": "从 JSON 恢复",
            "map_data": exported,
        },
    )
    assert response.status_code == 201, response.text
    imported = response.json()["data"]

    assert imported["id"] != source["id"]
    assert imported["map_id"] != source["map_id"]
    assert imported["name"] == "导入后的项目"
    assert imported["width"] == 96 and imported["height"] == 96

    imported_document = get_map(client, imported["map_id"])["map_data"]
    assert imported_document["map_id"] == imported["map_id"]
    assert imported_document["name"] == "导入后的项目"
    assert_cells_equal(imported_document["cells"], document["cells"])
    assert imported_document["layers"] == document["layers"]
    assert imported_document["features"] == document["features"]
    expected_generation = dict(document["generation"])
    expected_generation.setdefault("source", None)
    assert imported_document["generation"] == expected_generation
    assert imported_document["coordinate_system"] == document["coordinate_system"]


def test_import_without_name_uses_document_name(client: TestClient):
    source = create_project(client, name="原名项目")
    exported = client.get(f"/api/v1/maps/{source['map_id']}/export/json").json()

    response = client.post("/api/v1/projects/import", json={"map_data": exported})
    assert response.status_code == 201, response.text
    assert response.json()["data"]["name"] == "原名项目"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda doc: doc.update(schema_version="2.0"),
        lambda doc: doc["raster"].update(terrain=doc["raster"]["terrain"][:-16]),
        lambda doc: doc["features"][0].update(layer_id="layer-missing"),
        lambda doc: doc["features"][0].update(id=doc["features"][1]["id"]),
    ],
)
def test_import_rejects_invalid_documents(client: TestClient, mutate):
    source = create_project(client, name="非法导入")
    document = client.post(
        f"/api/v1/maps/{source['map_id']}/generate",
        json={"width": 64, "height": 64, "seed": 202601},
    ).json()["data"]["map_data"]
    assert save_map(client, source["map_id"], document).status_code == 200
    exported = client.get(f"/api/v1/maps/{source['map_id']}/export/json").json()
    assert len(exported["features"]) >= 2
    mutate(exported)

    response = client.post("/api/v1/projects/import", json={"map_data": exported})
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_import_does_not_modify_source_project(client: TestClient):
    source = create_project(client, name="源项目")
    exported = client.get(f"/api/v1/maps/{source['map_id']}/export/json").json()

    imported = client.post(
        "/api/v1/projects/import", json={"map_data": exported}
    ).json()["data"]
    imported_document = get_map(client, imported["map_id"])["map_data"]
    imported_document["cells"][0]["terrain"] = "land_cold_snow"
    assert save_map(client, imported["map_id"], imported_document).status_code == 200

    source_document = get_map(client, source["map_id"])["map_data"]
    assert source_document["cells"][0]["terrain"] == "land_flat_dry_farmland"
    assert client.get(f"/api/v1/projects/{source['id']}").status_code == 200


def test_large_map_uses_compact_transport(client: TestClient):
    """1024×1024 地图必须通过紧凑栅格读写，不能逐格 JSON。"""
    project = create_project(client, name="百万格大陆", width=1024, height=1024)
    assert project["width"] == 1024 and project["height"] == 1024

    payload = client.get(f"/api/v1/maps/{project['map_id']}")
    assert payload.status_code == 200
    document = payload.json()["data"]["map_data"]
    assert document["width"] == 1024
    assert "cells" not in document
    assert "raster" in document

    from app.services import map_storage

    decoded = decode_map_document(json.dumps(document))
    assert len(decoded["cells"]) == 1024 * 1024
    assert decoded["cells"][0]["terrain"] == "land_flat_dry_farmland"

    # 单格修改后整体回存，通道长度与地物编码必须仍被校验
    decoded["cells"].grid().set(
        0, map_storage.TERRAIN_CODES["land_mountain_mid"], 9000, 1200
    )
    compact = map_storage.public_view(decoded)
    saved = client.put(
        f"/api/v1/maps/{project['map_id']}", json={"map_data": compact}
    )
    assert saved.status_code == 200, saved.text

    reloaded = client.get(f"/api/v1/maps/{project['map_id']}").json()["data"]["map_data"]
    assert decode_map_document(json.dumps(reloaded))["cells"][0]["terrain"] == "land_mountain_mid"

    broken = dict(compact)
    broken["raster"] = {**compact["raster"], "elevation": compact["raster"]["elevation"][:-8]}
    rejected = client.put(
        f"/api/v1/maps/{project['map_id']}", json={"map_data": broken}
    )
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "VALIDATION_ERROR"
