"""地图业务逻辑：读取、保存、候选生成与 JSON 导出。"""

import json
import re

from app.core.database import get_connection
from app.core.errors import AppError
from app.schemas.map import CompactMapDocument, MapDocument, MapGenerateRequest
from app.services.documents import build_blank_document, build_generated_document
from app.services.map_storage import (
    decode_map_document,
    encode_map_document,
    public_view,
    read_stored_document,
    stored_from_public,
    with_cells,
)
from app.services.project_service import utc_now


def _get_map_row(map_id: str):
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT m.*, p.name AS project_name
            FROM maps m
            JOIN projects p ON p.id = m.project_id
            WHERE m.id = ?
            """,
            (map_id,),
        ).fetchone()
    if row is None:
        raise AppError(404, "MAP_NOT_FOUND", "地图不存在")
    return row


def get_map_meta(map_id: str) -> dict:
    row = _get_map_row(map_id)
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "project_name": row["project_name"],
        "updated_at": row["updated_at"],
    }


def get_map(map_id: str) -> dict:
    row = _get_map_row(map_id)
    # 直接返回紧凑栅格，不在后端还原百万格字典；前端按通道解码
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "width": row["width"],
        "height": row["height"],
        "seed": row["seed"],
        "generator_version": row["generator_version"],
        "map_data": read_stored_document(row["map_data"]),
        "updated_at": row["updated_at"],
    }


def resolve_document(map_id: str, payload: MapDocument | CompactMapDocument | None = None) -> dict:
    """获取用于检查或导出的文档，优先使用前端提交的当前编辑状态。"""
    row = _get_map_row(map_id)
    if payload is None:
        return decode_map_document(row["map_data"])

    data = payload.model_dump()
    if data["map_id"] != map_id:
        raise AppError(
            400,
            "MAP_ID_MISMATCH",
            "map_data.map_id 必须与路径中的地图 ID 一致",
            [{"field": "map_data.map_id", "message": "与路径地图 ID 不一致"}],
        )
    return with_cells(data)


def save_map(map_id: str, document: MapDocument | CompactMapDocument) -> dict:
    row = _get_map_row(map_id)
    if document.map_id != map_id:
        raise AppError(
            400,
            "MAP_ID_MISMATCH",
            "map_data.map_id 必须与路径中的地图 ID 一致",
            [{"field": "map_data.map_id", "message": "与路径地图 ID 不一致"}],
        )

    if isinstance(document, CompactMapDocument):
        encoded_map = stored_from_public(document.model_dump())
    else:
        encoded_map = encode_map_document(document.model_dump())
    now = utc_now()

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE maps
            SET width = ?, height = ?, seed = ?, generator_version = ?, map_data = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                document.width,
                document.height,
                document.generation.seed,
                document.generation.generator_version,
                encoded_map,
                now,
                map_id,
            ),
        )
        connection.execute(
            "UPDATE projects SET updated_at = ? WHERE id = ?",
            (now, row["project_id"]),
        )

    return {
        "map_id": map_id,
        "width": document.width,
        "height": document.height,
        "updated_at": now,
        "saved": True,
    }


def generate_map(map_id: str, payload: MapGenerateRequest) -> dict:
    row = _get_map_row(map_id)

    if payload.mode == "blank":
        document = build_blank_document(
            map_id=map_id,
            name=row["project_name"],
            width=payload.width,
            height=payload.height,
        )
        return {"map_id": map_id, "map_data": document}

    parameters = payload.model_dump(exclude={"width", "height", "seed", "mode"})
    document = build_generated_document(
        map_id=map_id,
        name=row["project_name"],
        width=payload.width,
        height=payload.height,
        seed=payload.seed,
        parameters=parameters,
        mode="random",
    )
    return {"map_id": map_id, "map_data": document}


def export_map_json(map_id: str) -> tuple[str, str]:
    row = _get_map_row(map_id)
    document = read_stored_document(row["map_data"])
    raw_name = document.get("name") or "map"
    safe_name = re.sub(r'[\\/:*?"<>|]+', "_", raw_name).strip() or "map"
    return json.dumps(document, ensure_ascii=False), f"{safe_name}.json"
