"""天地图代理与区域导入接口。

瓦片由后端携带 Key 获取，前端只访问 /tianditu/tiles，不接触 TIANDITU_KEY。
"""

from fastapi import APIRouter, Response
from starlette.concurrency import run_in_threadpool

from app.schemas.map import MapDocument, ProjectImportRequest
from app.schemas.tianditu import TiandituImportRequest
from app.services import project_service, tianditu_service

router = APIRouter(prefix="/tianditu", tags=["tianditu"])


@router.get("/status")
def get_status():
    return {"data": tianditu_service.status()}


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
            map_data=MapDocument.model_validate(document),
        ),
    )
    return {"data": project}
