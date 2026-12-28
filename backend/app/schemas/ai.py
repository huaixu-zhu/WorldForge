"""AI 助手请求 / 响应模型。"""

from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.map import MapPayload


class AiChatRequest(BaseModel):
    map_id: str = Field(min_length=1)
    message: str = Field(min_length=1, max_length=2000)
    map_data: Optional[MapPayload] = Field(default=None, union_mode="left_to_right")

    @field_validator("message")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        message = value.strip()
        if not message:
            raise ValueError("消息不能为空")
        return message


class AiAction(BaseModel):
    name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


class AiExecuteRequest(BaseModel):
    map_id: str = Field(min_length=1)
    message: Optional[str] = Field(default=None, max_length=2000)
    actions: list[AiAction] = Field(min_length=1, max_length=5)
    map_data: Optional[MapPayload] = Field(default=None, union_mode="left_to_right")


class AiOperationResult(BaseModel):
    name: str
    summary: str
    status: str
    changed: bool = False


class AiPendingAction(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    label: str


class AiChatResponse(BaseModel):
    message: str
    map_data: Optional[dict] = None
    operations: list[AiOperationResult] = Field(default_factory=list)
    pending_actions: list[AiPendingAction] = Field(default_factory=list)
    requires_confirmation: bool = False
    model: str


class AiStatusResponse(BaseModel):
    configured: bool
    provider: str = "deepseek"
    model: str
    base_url: str
