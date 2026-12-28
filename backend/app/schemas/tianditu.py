"""天地图区域导入请求模型。"""

import math
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.project import MAX_TOTAL_CELLS, MAX_TOTAL_CELLS_TEXT

Basemap = Literal["img", "vec", "ter"]


class BoundingBox(BaseModel):
    west: float = Field(ge=-180, le=180)
    south: float = Field(ge=-85, le=85)
    east: float = Field(ge=-180, le=180)
    north: float = Field(ge=-85, le=85)

    @field_validator("west", "south", "east", "north")
    @classmethod
    def finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("经纬度必须为有限数值")
        return value

    @model_validator(mode="after")
    def check_order(self):
        if self.west >= self.east:
            raise ValueError("west 必须小于 east")
        if self.south >= self.north:
            raise ValueError("south 必须小于 north")
        return self


class TiandituPlanRequest(BaseModel):
    """前端自行拉取瓦片时的拼接计划，纯坐标计算，不访问天地图。"""

    bbox: BoundingBox
    max_tiles: int = Field(default=64, ge=1, le=256)


class TiandituImportRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=80)
    width: int = Field(default=256, ge=64, le=1024)
    height: int = Field(default=256, ge=64, le=1024)
    basemap: Basemap = "img"
    bbox: BoundingBox
    # 浏览器直连天地图时上传的拼接图（data URL 或 base64），提供后后端不再访问上游
    image: Optional[str] = None
    # 同范围的矢量底图（data URL 或 base64），仅用于提取准确的水系边界
    mask_image: Optional[str] = None
    # 前端拼接使用的缩放级别，仅用于记录来源
    zoom: Optional[int] = Field(default=None, ge=3, le=18)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        name = value.strip()
        if not name:
            raise ValueError("项目名称不能为空")
        return name

    @model_validator(mode="after")
    def check_cells(self):
        if self.width * self.height > MAX_TOTAL_CELLS:
            raise ValueError(f"地图总格数不得超过 {MAX_TOTAL_CELLS_TEXT}")
        return self
