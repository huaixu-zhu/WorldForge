"""健康检查响应模型，与 docs/API.md 的统一响应结构保持一致。"""

from pydantic import BaseModel


class HealthData(BaseModel):
    status: str
    service: str


class HealthResponse(BaseModel):
    data: HealthData
