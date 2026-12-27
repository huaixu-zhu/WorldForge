"""真实 DeepSeek 调用测试：只有配置后端 DEEPSEEK_API_KEY 后才会执行。"""

import pytest
from fastapi.testclient import TestClient

from app.core.config import DEEPSEEK_API_KEY
from app.main import app


@pytest.mark.skipif(not DEEPSEEK_API_KEY, reason="未配置 DEEPSEEK_API_KEY")
def test_real_deepseek_query_map():
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/projects",
            json={"name": "AI 真实调用测试", "width": 64, "height": 64},
        )
        assert created.status_code == 201
        project = created.json()["data"]

        document = client.get(f"/api/v1/maps/{project['map_id']}").json()["data"]["map_data"]
        response = client.post(
            "/api/v1/ai/chat",
            json={
                "map_id": project["map_id"],
                "message": "当前地图有多少座湖泊？请使用工具查询后回答。",
                "map_data": document,
            },
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["message"].strip()
        assert any(item["name"] == "query_map" for item in data["operations"])
