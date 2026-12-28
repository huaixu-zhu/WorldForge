"""地图文档、保存与生成请求模型。

字段与 docs/DATABASE.md / docs/API.md 保持一致，所有范围与结构校验在此完成。
"""

import math
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.terrain import TERRAIN_CODES, VISIBILITY_KEYS
from app.schemas.project import MAX_TOTAL_CELLS

# 三级地物代码即 terrain 枚举取值，来源见 app/core/terrain.py
TerrainType = Literal[*TERRAIN_CODES]

LayerType = Literal["terrain", "water", "ecology", "annotation", "custom"]
FeatureType = Literal["river", "marker", "region"]


class CellData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    elevation: float = Field(ge=0, le=1, allow_inf_nan=False)
    moisture: float = Field(ge=0, le=1, allow_inf_nan=False)
    terrain: TerrainType


class CoordinateSystem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: Literal["grid"]
    origin: Literal["top_left"]
    x_direction: Literal["right"]
    y_direction: Literal["down"]
    cell_order: Literal["row_major"]


class GenerationParameters(BaseModel):
    model_config = ConfigDict(extra="ignore")

    continent_count: Optional[int] = Field(default=None, ge=1, le=8)
    ocean_ratio: Optional[float] = Field(default=None, ge=0.2, le=0.85)
    mountain_density: Optional[float] = Field(default=None, ge=0, le=0.6)
    forest_density: Optional[float] = Field(default=None, ge=0, le=1)
    river_count: Optional[int] = Field(default=None, ge=0, le=20)
    lake_count: Optional[int] = Field(default=None, ge=0, le=20)


class MapSource(BaseModel):
    """外部底图来源，用于记录天地图区域导入的出处。"""

    model_config = ConfigDict(extra="ignore")

    provider: str = "tianditu"
    bbox: list[float] = Field(min_length=4, max_length=4)
    zoom: int = Field(ge=0, le=18)
    basemap: str = "img"
    attribution: str = "© 天地图"
    imported_at: Optional[str] = None

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, value: list[float]) -> list[float]:
        if not all(math.isfinite(item) for item in value):
            raise ValueError("bbox 必须为有限数值")
        west, south, east, north = value
        if west >= east or south >= north:
            raise ValueError("bbox 必须满足 west < east 且 south < north")
        return value


class GenerationMetadata(BaseModel):
    model_config = ConfigDict(extra="ignore")

    mode: Literal["random", "blank", "imported"]
    seed: Optional[int] = Field(default=None, ge=0, le=2_147_483_647)
    generator_version: Optional[str] = None
    parameters: GenerationParameters = Field(default_factory=GenerationParameters)
    source: Optional[MapSource] = None


class LayerData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    type: LayerType
    visible: bool = True
    locked: bool = False
    opacity: float = Field(default=1.0, ge=0, le=1)
    sort_order: int = 0


def _validate_point(point: Any, label: str = "坐标") -> list[float]:
    if not isinstance(point, list) or len(point) != 2:
        raise ValueError(f"{label}必须为 [x, y] 两个数值")
    if not all(isinstance(value, (int, float)) and math.isfinite(value) for value in point):
        raise ValueError(f"{label}必须为有限数值")
    return [float(point[0]), float(point[1])]


class FeatureGeometry(BaseModel):
    """要素几何：点、线、面（面为环列表，环首尾闭合，单位为目标地图格坐标）。"""

    model_config = ConfigDict(extra="ignore")

    type: Literal["Point", "LineString", "Polygon"]
    coordinates: list[Any]

    @model_validator(mode="after")
    def validate_shape(self):
        if self.type == "Point":
            if len(self.coordinates) != 1:
                raise ValueError("Point 要素必须包含且仅包含一个坐标")
            _validate_point(self.coordinates[0])
            return self

        if self.type == "LineString":
            if len(self.coordinates) < 2:
                raise ValueError("LineString 要素至少需要两个坐标点")
            for point in self.coordinates:
                _validate_point(point)
            return self

        # Polygon：coordinates 为环列表，首环为外环，其余为内环（洞）
        if not self.coordinates:
            raise ValueError("Polygon 要素至少需要一个环")
        for ring_index, ring in enumerate(self.coordinates):
            if not isinstance(ring, list) or len(ring) < 4:
                raise ValueError("Polygon 的每个环至少需要 4 个坐标（首尾闭合）")
            for point in ring:
                _validate_point(point, f"Polygon 第 {ring_index + 1} 个环的坐标")
            first = ring[0]
            last = ring[-1]
            if float(first[0]) != float(last[0]) or float(first[1]) != float(last[1]):
                raise ValueError("Polygon 的每个环必须首尾闭合")
        return self


class MapFeature(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64)
    type: FeatureType
    name: str = Field(min_length=1, max_length=80)
    layer_id: str = Field(min_length=1, max_length=64)
    geometry: FeatureGeometry
    properties: dict[str, Any] = Field(default_factory=dict)


class MapStyle(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = "fantasy"
    version: str = "1.0"


class MapDocument(BaseModel):
    model_config = ConfigDict(extra="ignore")

    schema_version: Literal["1.0"]
    map_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=80)
    width: int = Field(ge=64, le=1024)
    height: int = Field(ge=64, le=1024)
    coordinate_system: CoordinateSystem
    generation: GenerationMetadata
    cells: list[CellData]
    layers: list[LayerData]
    features: list[MapFeature] = Field(default_factory=list)
    style: MapStyle = Field(default_factory=MapStyle)
    # 三级地物显隐：键为一级、二级分组 ID 或三级代码；缺省表示全部可见
    terrain_visibility: dict[str, bool] = Field(default_factory=dict)

    @field_validator("terrain_visibility")
    @classmethod
    def validate_visibility(cls, value: dict[str, bool]) -> dict[str, bool]:
        unknown = [key for key in value if key not in VISIBILITY_KEYS]
        if unknown:
            raise ValueError(f"未知的地物分类：{', '.join(sorted(unknown))}")
        return value

    @model_validator(mode="after")
    def validate_document(self):
        if self.width * self.height > MAX_TOTAL_CELLS:
            raise ValueError("地图总格数不得超过 262,144")
        if len(self.cells) != self.width * self.height:
            raise ValueError("cells 数量必须等于 width * height")

        layer_ids = [layer.id for layer in self.layers]
        if not layer_ids:
            raise ValueError("地图至少需要一个图层")
        if len(set(layer_ids)) != len(layer_ids):
            raise ValueError("图层 ID 不能重复")

        feature_ids = [feature.id for feature in self.features]
        if len(set(feature_ids)) != len(feature_ids):
            raise ValueError("要素 ID 不能重复")

        layer_id_set = set(layer_ids)
        for feature in self.features:
            if feature.layer_id not in layer_id_set:
                raise ValueError(f"要素 {feature.id} 引用了不存在的图层")
            for point in _feature_points(feature.geometry):
                x, y = point
                if not (0 <= x < self.width and 0 <= y < self.height):
                    raise ValueError(f"要素 {feature.id} 的坐标超出地图边界")
        return self


def _feature_points(geometry: FeatureGeometry) -> list[list[float]]:
    """按点展开几何坐标，面要素展开为各环上的点。"""
    if geometry.type == "Polygon":
        return [point for ring in geometry.coordinates for point in ring]
    return list(geometry.coordinates)


class MapSaveRequest(BaseModel):
    map_data: MapDocument


class ProjectImportRequest(BaseModel):
    """从导出的 MapDocument JSON 新建项目。"""

    name: Optional[str] = Field(default=None, max_length=80)
    description: Optional[str] = Field(default=None, max_length=500)
    map_data: MapDocument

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
        description = value.strip()
        return description or None


class MapSaveResponse(BaseModel):
    map_id: str
    width: int
    height: int
    updated_at: str
    saved: bool = True


class MapDetail(BaseModel):
    id: str
    project_id: str
    width: int
    height: int
    seed: Optional[int] = None
    generator_version: Optional[str] = None
    map_data: MapDocument
    updated_at: str


class MapCheckRequest(BaseModel):
    """规则检查可针对已保存地图，也可针对前端当前编辑状态。"""

    map_data: Optional[MapDocument] = None
    disabled_rules: list[str] = Field(default_factory=list, max_length=20)


class MapExportRequest(BaseModel):
    """导出当前编辑状态；不传 map_data 时使用数据库中的已保存版本。"""

    map_data: Optional[MapDocument] = None


class MapGenerateRequest(BaseModel):
    width: int = Field(default=256, ge=64, le=1024)
    height: int = Field(default=256, ge=64, le=1024)
    seed: int = Field(default=202601, ge=0, le=2_147_483_647)
    mode: Literal["random", "blank"] = "random"
    continent_count: int = Field(default=2, ge=1, le=8)
    ocean_ratio: float = Field(default=0.55, ge=0.2, le=0.85)
    mountain_density: float = Field(default=0.18, ge=0, le=0.6)
    forest_density: float = Field(default=0.35, ge=0, le=1)
    river_count: int = Field(default=4, ge=0, le=20)
    lake_count: int = Field(default=3, ge=0, le=20)

    @model_validator(mode="after")
    def check_cells(self):
        if self.width * self.height > MAX_TOTAL_CELLS:
            raise ValueError("地图总格数不得超过 262,144")
        return self


class MapGenerateResponse(BaseModel):
    map_id: str
    map_data: MapDocument
