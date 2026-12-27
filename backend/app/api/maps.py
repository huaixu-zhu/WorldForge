"""地图相关 API 路由。"""

from urllib.parse import quote

from fastapi import APIRouter, Response

from app.core.errors import AppError
from app.schemas.map import (
    MapCheckRequest,
    MapExportRequest,
    MapGenerateRequest,
    MapSaveRequest,
)
from app.services import map_check, map_export, map_service

router = APIRouter(prefix="/maps", tags=["maps"])


@router.post("/{map_id}/check")
def check_map(map_id: str, payload: MapCheckRequest):
    document = map_service.resolve_document(map_id, payload.map_data)
    return {"data": map_check.check_map(document, payload.disabled_rules)}


@router.post("/{map_id}/export/{export_format}")
def export_current_map(
    map_id: str,
    export_format: str,
    payload: MapExportRequest | None = None,
):
    if export_format not in {"json", "svg", "geojson"}:
        raise AppError(
            400,
            "EXPORT_FORMAT_UNSUPPORTED",
            "仅支持 json、svg、geojson；PNG 由前端按当前画布导出",
        )

    document = map_service.resolve_document(
        map_id, payload.map_data if payload is not None else None
    )
    content, media_type, filename = map_export.export_content(document, export_format)
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
        },
    )


@router.get("/{map_id}")
def get_map(map_id: str):
    return {"data": map_service.get_map(map_id)}


@router.put("/{map_id}")
def save_map(map_id: str, payload: MapSaveRequest):
    return {"data": map_service.save_map(map_id, payload.map_data)}


@router.post("/{map_id}/generate")
def generate_map(map_id: str, payload: MapGenerateRequest):
    return {"data": map_service.generate_map(map_id, payload)}


@router.get("/{map_id}/export/json")
def export_map_json(map_id: str):
    content, filename = map_service.export_map_json(map_id)
    return Response(
        content=content,
        media_type="application/json",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
        },
    )
