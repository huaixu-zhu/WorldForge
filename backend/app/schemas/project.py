"""项目相关请求与响应模型。"""

from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_TOTAL_CELLS = 1_048_576
MAX_TOTAL_CELLS_TEXT = "1,048,576"


def _validate_cells_limit(width: int, height: int) -> None:
    if width * height > MAX_TOTAL_CELLS:
        raise ValueError(f"地图总格数不得超过 {MAX_TOTAL_CELLS_TEXT}")


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: Optional[str] = Field(default=None, max_length=500)
    width: int = Field(default=256, ge=64, le=1024)
    height: int = Field(default=256, ge=64, le=1024)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("项目名称不能为空")
        return name

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        description = value.strip()
        return description or None

    @model_validator(mode="after")
    def check_cells(self):
        _validate_cells_limit(self.width, self.height)
        return self


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    description: Optional[str] = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        name = value.strip()
        if not name:
            raise ValueError("项目名称不能为空")
        return name

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip()


class ProjectCopyRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        name = value.strip()
        if not name:
            raise ValueError("项目名称不能为空")
        return name


class ProjectSummary(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    map_id: str
    width: int
    height: int
    created_at: str
    updated_at: str
