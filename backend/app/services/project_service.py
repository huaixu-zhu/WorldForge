"""项目业务逻辑：创建、查询、更新、删除、复制。

所有写操作在单个 SQLite 事务中完成，失败自动回滚。
"""

import uuid
from datetime import datetime, timezone

from app.core.database import get_connection
from app.core.errors import AppError
from app.schemas.map import CompactMapDocument, ProjectImportRequest
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.services.documents import build_blank_document
from app.services.map_storage import (
    encode_map_document,
    reidentify_stored_document,
    stored_from_public,
)

PROJECT_SELECT = """
SELECT p.id, p.name, p.description,
       m.id AS map_id, m.width, m.height,
       p.created_at, p.updated_at
FROM projects p
JOIN maps m ON m.project_id = p.id
"""


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _summary(row) -> dict:
    return dict(row)


def list_projects(limit: int, offset: int) -> tuple[list[dict], int]:
    with get_connection() as connection:
        total = connection.execute("SELECT COUNT(*) AS total FROM projects").fetchone()["total"]
        rows = connection.execute(
            PROJECT_SELECT + " ORDER BY p.updated_at DESC, p.created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    return [_summary(row) for row in rows], total


def get_project(project_id: str) -> dict:
    with get_connection() as connection:
        row = connection.execute(PROJECT_SELECT + " WHERE p.id = ?", (project_id,)).fetchone()
    if row is None:
        raise AppError(404, "PROJECT_NOT_FOUND", "项目不存在")
    return _summary(row)


def create_project(payload: ProjectCreate) -> dict:
    project_id = str(uuid.uuid4())
    map_id = str(uuid.uuid4())
    now = utc_now()

    document = build_blank_document(map_id, payload.name, payload.width, payload.height)
    encoded_map = encode_map_document(document)

    with get_connection() as connection:
        connection.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (project_id, payload.name, payload.description, now, now),
        )
        connection.execute(
            """
            INSERT INTO maps (id, project_id, width, height, seed, generator_version, map_data, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (map_id, project_id, payload.width, payload.height, None, None, encoded_map, now, now),
        )
        row = connection.execute(PROJECT_SELECT + " WHERE p.id = ?", (project_id,)).fetchone()

    return _summary(row)


def update_project(project_id: str, payload: ProjectUpdate) -> dict:
    get_project(project_id)

    fields = {}
    if payload.name is not None:
        fields["name"] = payload.name
    if payload.description is not None:
        fields["description"] = payload.description

    now = utc_now()
    with get_connection() as connection:
        if fields:
            assignments = ", ".join(f"{key} = ?" for key in fields)
            connection.execute(
                f"UPDATE projects SET {assignments}, updated_at = ? WHERE id = ?",
                (*fields.values(), now, project_id),
            )
        else:
            connection.execute(
                "UPDATE projects SET updated_at = ? WHERE id = ?",
                (now, project_id),
            )
        row = connection.execute(PROJECT_SELECT + " WHERE p.id = ?", (project_id,)).fetchone()

    return _summary(row)


def delete_project(project_id: str) -> None:
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        if cursor.rowcount == 0:
            raise AppError(404, "PROJECT_NOT_FOUND", "项目不存在")


def copy_project(project_id: str, name: str | None = None) -> dict:
    source = get_project(project_id)

    with get_connection() as connection:
        map_row = connection.execute(
            "SELECT * FROM maps WHERE project_id = ?", (project_id,)
        ).fetchone()

    if map_row is None:
        raise AppError(404, "MAP_NOT_FOUND", "项目没有可复制的地图")

    base_name = name or f"{source['name']} 副本"
    copy_name = base_name[:80]
    new_project_id = str(uuid.uuid4())
    new_map_id = str(uuid.uuid4())
    now = utc_now()

    # 复制只改写元信息，不重新解码/压缩百万格栅格
    encoded_map = reidentify_stored_document(map_row["map_data"], new_map_id, copy_name)

    with get_connection() as connection:
        connection.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (new_project_id, copy_name, source["description"], now, now),
        )
        connection.execute(
            """
            INSERT INTO maps (id, project_id, width, height, seed, generator_version, map_data, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_map_id,
                new_project_id,
                map_row["width"],
                map_row["height"],
                map_row["seed"],
                map_row["generator_version"],
                encoded_map,
                now,
                now,
            ),
        )
        row = connection.execute(
            PROJECT_SELECT + " WHERE p.id = ?", (new_project_id,)
        ).fetchone()
    return _summary(row)


def import_project(payload: ProjectImportRequest) -> dict:
    """从导出的地图 JSON 导入为全新项目，避免覆盖已有项目或地图 ID。"""
    project_id = str(uuid.uuid4())
    map_id = str(uuid.uuid4())
    now = utc_now()

    source = payload.map_data
    document = source.model_dump()
    project_name = payload.name or document["name"]
    document["map_id"] = map_id
    document["name"] = project_name
    encoded_map = (
        stored_from_public(document)
        if isinstance(source, CompactMapDocument)
        else encode_map_document(document)
    )

    generation = document.get("generation") or {}
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (
                project_id,
                project_name,
                payload.description or "从 JSON 备份导入",
                now,
                now,
            ),
        )
        connection.execute(
            """
            INSERT INTO maps (id, project_id, width, height, seed, generator_version, map_data, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                map_id,
                project_id,
                document["width"],
                document["height"],
                generation.get("seed"),
                generation.get("generator_version"),
                encoded_map,
                now,
                now,
            ),
        )
        row = connection.execute(PROJECT_SELECT + " WHERE p.id = ?", (project_id,)).fetchone()

    return _summary(row)
