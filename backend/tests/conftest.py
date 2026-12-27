"""测试环境：使用独立的临时 SQLite 数据库，避免污染开发数据。"""

import os
import tempfile
from pathlib import Path

import pytest

TEST_DIR = Path(tempfile.mkdtemp(prefix="worldforge-test-"))
os.environ["WORLDFORGE_DATA_DIR"] = str(TEST_DIR)
os.environ["WORLDFORGE_DB_PATH"] = str(TEST_DIR / "worldforge-test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import get_connection, init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_database():
    init_db()
    with get_connection() as connection:
        connection.execute("DELETE FROM maps")
        connection.execute("DELETE FROM projects")
    yield


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def create_project(client: TestClient, name: str = "测试大陆", width: int = 64, height: int = 64) -> dict:
    response = client.post(
        "/api/v1/projects",
        json={"name": name, "description": "测试项目", "width": width, "height": height},
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]
