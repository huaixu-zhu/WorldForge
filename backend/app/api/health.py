"""健康检查接口。"""

from fastapi import APIRouter

from app.schemas.health import HealthData, HealthResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse, summary="服务健康检查")
def health_check() -> HealthResponse:
    return HealthResponse(
        data=HealthData(status="ok", service="worldforge-api"),
    )
