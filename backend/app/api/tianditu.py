"""天地图代理与区域导入接口。

瓦片有两条路径：
- 本地开发：后端携带 Key 代理 /tianditu/tiles，前端不接触 Key。
- 线上部署：Render 等境外出口 IP 会被天地图 WAF 拦截（HTTP 418），
  前端按 /tianditu/plan 直接用浏览器拉取瓦片，拼接后把图片交给 /tianditu/import。
"""

from fastapi import APIRouter, Response
from starlette.concurrency import run_in_threadpool

from app.schemas.map import CompactMapDocument, ProjectImportRequest
from app.schemas.tianditu import TiandituImportRequest, TiandituPlanRequest
from app.services import project_service, tianditu_service

router = APIRouter(prefix="/tianditu", tags=["tianditu"])


@router.get("/status")
def get_status():
    return {"data": tianditu_service.status()}


@router.post("/plan")
def plan_region(payload: TiandituPlanRequest):
    return {
        "data": tianditu_service.plan_region(payload.bbox, payload.max_tiles)
    }


@router.get("/tiles/{layer}/{z}/{x}/{y}")
async def get_tile(layer: str, z: int, x: int, y: int):
    content, media_type = await tianditu_service.get_tile(layer, z, x, y)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.post("/import", status_code=201)
async def import_region(payload: TiandituImportRequest):
    document = await tianditu_service.build_document(payload)
    project = await run_in_threadpool(
        project_service.import_project,
        ProjectImportRequest(
            name=payload.name,
            description="从天地图区域导入",
            map_data=CompactMapDocument.model_validate(document),
        ),
    )
    return {"data": project}
