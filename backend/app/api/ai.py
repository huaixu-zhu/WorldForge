"""AI 地图助手 API。"""

from fastapi import APIRouter, Query

from app.core.errors import AppError
from app.schemas.ai import AiChatRequest, AiExecuteRequest
from app.services import ai_service, map_service, map_storage

router = APIRouter(prefix="/ai", tags=["ai"])
operations_router = APIRouter(tags=["ai"])


def _resolve_document(map_id: str, map_data):
    meta = map_service.get_map_meta(map_id)
    if map_data is not None:
        document = map_data.model_dump()
        if document["map_id"] != map_id:
            raise AppError(
                400,
                "MAP_ID_MISMATCH",
                "map_data.map_id 必须与路径中的地图 ID 一致",
            )
    else:
        document = map_service.get_map(map_id)["map_data"]
    # 统一成可逐格访问的视图，AI 工具无需关心是完整 cells 还是紧凑栅格
    return meta, map_storage.with_cells(document)


def _public_result(result: dict) -> dict:
    """AI 结果回传前端时统一为紧凑栅格，避免百万格 JSON。"""
    if result.get("map_data"):
        result = {**result, "map_data": map_storage.public_view(result["map_data"])}
    return result


@router.get("/status")
def ai_status():
    return {"data": ai_service.get_ai_status()}


@router.post("/chat")
async def ai_chat(payload: AiChatRequest):
    meta, document = _resolve_document(payload.map_id, payload.map_data)
    result = await ai_service.chat(document, payload.message, meta["project_id"])
    return {"data": _public_result(result)}


@router.post("/execute")
def ai_execute(payload: AiExecuteRequest):
    meta, document = _resolve_document(payload.map_id, payload.map_data)
    actions = [action.model_dump() for action in payload.actions]
    result = ai_service.execute_confirmed(
        document,
        actions,
        meta["project_id"],
        payload.message or "用户确认执行 AI 破坏性操作",
    )
    return {"data": _public_result(result)}


@operations_router.get("/maps/{map_id}/ai/operations")
def list_ai_operations(
    map_id: str,
    limit: int = Query(default=20, ge=1, le=100),
):
    map_service.get_map_meta(map_id)
    items = ai_service.list_operations(map_id, limit)
    return {"data": items, "meta": {"total": len(items), "limit": limit}}
