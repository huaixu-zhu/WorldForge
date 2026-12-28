"""地图文档的紧凑存储与传输编码。

百万格级别的地图无法再用「每格一个 JSON 对象」的形式在数据库、接口与内存之间
传递，因此栅格统一按通道保存：

- terrain：每格 1 字节，三级地物编码
- elevation / moisture：每格 2 字节（小端），按 1/10000 量化
- 三个通道分别使用 zlib 压缩后再 base64

对外接口（GET/PUT /maps/{id}）与数据库使用同一套紧凑字段 ``raster``，
算法侧通过 :class:`RasterCells` 惰性视图按需还原单个格子，避免百万级字典常驻。
"""

import base64
import json
import sys
import zlib
from array import array
from typing import Any, Optional

from app.core.errors import AppError
from app.core.terrain import TERRAIN_CODES as TERRAIN_ENUM

STORAGE_VERSION = "compact-2.0"
ENCODING = "zlib+base64"
CELL_ORDER = "row_major"
VALUE_SCALE = 10_000
DEFAULT_TERRAIN_CODE = 0

# 三级地物按目录顺序编码为 0..N-1，编码表随目录固定
TERRAIN_CODES = {code: index for index, code in enumerate(TERRAIN_ENUM)}
TERRAIN_BY_CODE = {code: terrain for terrain, code in TERRAIN_CODES.items()}
TERRAIN_CODE_COUNT = len(TERRAIN_CODES)


def clamp_value(value: Any) -> int:
    """把 0–1 的数值量化为 0–10000 的整数。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0
    if number != number:  # NaN
        return 0
    return min(VALUE_SCALE, max(0, round(number * VALUE_SCALE)))


def terrain_code_of(terrain: Any) -> int:
    code = TERRAIN_CODES.get(terrain)
    if code is None:
        raise AppError(422, "VALIDATION_ERROR", f"未知地形类型：{terrain}")
    return code


def _encode_channel(payload: bytes) -> str:
    return base64.b64encode(zlib.compress(payload, level=6)).decode("ascii")


def _u16_to_bytes(values: array) -> bytes:
    """按小端输出 16 位通道，与前端 DataView 约定一致。"""
    buffer = array("H", values)
    if sys.byteorder != "little":  # pragma: no cover - 仅大端平台
        buffer.byteswap()
    return buffer.tobytes()


def _u16_from_bytes(payload: bytes) -> array:
    values = array("H", payload)
    if sys.byteorder != "little":  # pragma: no cover - 仅大端平台
        values.byteswap()
    return values


def _decode_channel(value: str, expected_length: int, field: str) -> bytes:
    try:
        payload = zlib.decompress(base64.b64decode(value, validate=True))
    except Exception as exc:  # zlib / base64 均可能抛出不同异常
        raise AppError(500, "MAP_DATA_CORRUPTED", "地图存储数据已损坏，无法读取") from exc
    if len(payload) != expected_length:
        raise AppError(
            500,
            "MAP_DATA_CORRUPTED",
            f"地图栅格通道 {field} 长度不正确，无法读取",
        )
    return payload


class RasterGrid:
    """按通道保存的栅格数据，是生成、编辑与存储之间的中间表示。

    terrain 使用 0–255 的地物编码，elevation / moisture 使用 0–10000 的量化值，
    与紧凑存储格式一一对应，可直接编解码，无需逐格字典。
    """

    __slots__ = ("width", "height", "terrain", "elevation", "moisture")

    def __init__(
        self,
        width: int,
        height: int,
        terrain: Optional[bytearray] = None,
        elevation: Optional[array] = None,
        moisture: Optional[array] = None,
    ) -> None:
        total = width * height
        self.width = width
        self.height = height
        self.terrain = bytearray(total) if terrain is None else bytearray(terrain)
        if elevation is None:
            self.elevation = array("H", [VALUE_SCALE // 2]) * total
        else:
            self.elevation = array("H", elevation)
        if moisture is None:
            self.moisture = array("H", [VALUE_SCALE // 2]) * total
        else:
            self.moisture = array("H", moisture)

        if len(self.terrain) != total or len(self.elevation) != total or len(self.moisture) != total:
            raise AppError(422, "VALIDATION_ERROR", "栅格通道长度必须等于 width * height")

    @classmethod
    def blank(cls, width: int, height: int, terrain: Any, elevation: float = 0.5, moisture: float = 0.5):
        grid = cls(width, height)
        grid.fill(terrain_code_of(terrain), clamp_value(elevation), clamp_value(moisture))
        return grid

    def fill(self, code: int, elevation: int, moisture: int) -> None:
        total = self.width * self.height
        self.terrain[:] = bytes([code]) * total
        self.elevation[:] = array("H", [elevation]) * total
        self.moisture[:] = array("H", [moisture]) * total

    def set(self, index: int, code: int, elevation: int, moisture: int) -> None:
        self.terrain[index] = code
        self.elevation[index] = elevation
        self.moisture[index] = moisture

    def set_value(self, index: int, terrain: Any, elevation: Any, moisture: Any) -> None:
        self.set(
            index,
            terrain_code_of(terrain),
            clamp_value(elevation),
            clamp_value(moisture),
        )

    def copy(self) -> "RasterGrid":
        return RasterGrid(
            self.width,
            self.height,
            bytearray(self.terrain),
            array("H", self.elevation),
            array("H", self.moisture),
        )

    def to_payload(self) -> dict[str, Any]:
        return {
            "encoding": ENCODING,
            "cell_order": CELL_ORDER,
            "value_scale": VALUE_SCALE,
            "terrain": _encode_channel(bytes(self.terrain)),
            "elevation": _encode_channel(_u16_to_bytes(self.elevation)),
            "moisture": _encode_channel(_u16_to_bytes(self.moisture)),
        }

    @classmethod
    def from_payload(cls, raster: dict[str, Any], width: int, height: int, *, corrupt_code: int = 500) -> "RasterGrid":
        if not isinstance(raster, dict) or raster.get("encoding") != ENCODING:
            raise AppError(corrupt_code, "MAP_DATA_CORRUPTED", "不支持的地图栅格存储编码")

        total = width * height
        try:
            terrain_bytes = _decode_channel(raster.get("terrain", ""), total, "terrain")
            elevation_bytes = _decode_channel(raster.get("elevation", ""), total * 2, "elevation")
            moisture_bytes = _decode_channel(raster.get("moisture", ""), total * 2, "moisture")
        except AppError:
            if corrupt_code == 500:
                raise
            raise AppError(corrupt_code, "VALIDATION_ERROR", "地图栅格数据无法解码") from None

        if terrain_bytes and max(terrain_bytes) >= TERRAIN_CODE_COUNT:
            raise AppError(corrupt_code, "VALIDATION_ERROR", "地图栅格包含未知地形编码")

        return cls(
            width,
            height,
            bytearray(terrain_bytes),
            _u16_from_bytes(elevation_bytes),
            _u16_from_bytes(moisture_bytes),
        )

    def cells(self) -> "RasterCells":
        return RasterCells(self)


class RasterCells:
    """cells 的惰性视图：兼容逐格访问，但不产生常驻的百万级字典。"""

    __slots__ = ("_grid", "_raster", "_size")

    def __init__(
        self,
        grid: Optional[RasterGrid] = None,
        raster: Optional[dict[str, Any]] = None,
        size: Optional[tuple[int, int]] = None,
    ) -> None:
        self._grid = grid
        self._raster = raster
        self._size = size
        if grid is not None:
            self._size = (grid.width, grid.height)

    def grid(self) -> RasterGrid:
        if self._grid is None:
            width, height = self._size or (0, 0)
            self._grid = RasterGrid.from_payload(self._raster or {}, width, height)
            self._raster = None
        return self._grid

    @property
    def terrain(self) -> bytearray:
        return self.grid().terrain

    @property
    def codes(self) -> bytearray:
        """地物编码通道，算法可据此做 O(1) 的地物判断。"""
        return self.grid().terrain

    def __len__(self) -> int:
        if self._grid is not None:
            return self._grid.width * self._grid.height
        width, height = self._size or (0, 0)
        return width * height

    def __getitem__(self, index: int) -> dict[str, Any]:
        if isinstance(index, slice):
            return [self[position] for position in range(*index.indices(len(self)))]
        grid = self.grid()
        total = grid.width * grid.height
        if index < 0:
            index += total
        if index < 0 or index >= total:
            raise IndexError(index)
        return {
            "terrain": TERRAIN_BY_CODE[grid.terrain[index]],
            "elevation": grid.elevation[index] / VALUE_SCALE,
            "moisture": grid.moisture[index] / VALUE_SCALE,
        }

    def __iter__(self):
        grid = self.grid()
        for index in range(grid.width * grid.height):
            yield {
                "terrain": TERRAIN_BY_CODE[grid.terrain[index]],
                "elevation": grid.elevation[index] / VALUE_SCALE,
                "moisture": grid.moisture[index] / VALUE_SCALE,
            }


META_EXCLUDED = frozenset({"cells", "raster", "storage_version"})


def _meta(document: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in document.items() if key not in META_EXCLUDED}


def grid_from_cells(width: int, height: int, cells) -> RasterGrid:
    total = width * height
    if len(cells) != total:
        raise AppError(422, "VALIDATION_ERROR", "cells 数量必须等于 width * height")

    grid = RasterGrid(width, height)
    terrain_channel = grid.terrain
    elevation_channel = grid.elevation
    moisture_channel = grid.moisture

    for index in range(total):
        cell = cells[index]
        if not isinstance(cell, dict):
            raise AppError(422, "VALIDATION_ERROR", f"第 {index} 格数据格式无效")
        terrain_channel[index] = terrain_code_of(cell.get("terrain"))
        elevation_channel[index] = clamp_value(cell.get("elevation"))
        moisture_channel[index] = clamp_value(cell.get("moisture"))

    return grid


def _dump_compact(meta: dict[str, Any], raster: dict[str, Any]) -> str:
    stored = dict(meta)
    stored["storage_version"] = STORAGE_VERSION
    stored["raster"] = {
        "encoding": raster.get("encoding", ENCODING),
        "cell_order": raster.get("cell_order", CELL_ORDER),
        "value_scale": raster.get("value_scale", VALUE_SCALE),
        "terrain": raster["terrain"],
        "elevation": raster["elevation"],
        "moisture": raster["moisture"],
    }
    return json.dumps(stored, ensure_ascii=False, separators=(",", ":"))


def encode_map_document(document: dict[str, Any]) -> str:
    """将 MapDocument（cells 或 raster 两种形态）编码为紧凑 JSON 字符串。"""
    width = int(document["width"])
    height = int(document["height"])
    if width * height <= 0:
        raise AppError(422, "VALIDATION_ERROR", "地图尺寸必须大于 0")

    cells = document.get("cells")
    raster = document.get("raster")
    meta = _meta(document)

    if isinstance(cells, RasterCells):
        return _dump_compact(meta, cells.grid().to_payload())
    if raster is not None and cells is None:
        RasterGrid.from_payload(raster, width, height, corrupt_code=422)
        return _dump_compact(meta, raster)
    if cells is not None:
        return _dump_compact(meta, grid_from_cells(width, height, cells).to_payload())

    raise AppError(422, "VALIDATION_ERROR", "地图缺少 cells 或 raster 栅格数据")


def decode_map_document(raw: str) -> dict[str, Any]:
    """还原为带 cells 视图的文档，供检查、导出与 AI 工具按需访问。"""
    stored = _load(raw)
    if "cells" in stored:
        return stored
    if "raster" not in stored:
        raise AppError(
            500,
            "MAP_DATA_LEGACY",
            "旧版地形数据不再兼容，请重新生成或重新导入该地图",
        )

    width = int(stored["width"])
    height = int(stored["height"])
    document = {key: value for key, value in stored.items() if key not in {"raster", "storage_version"}}
    document["cells"] = RasterCells(raster=stored["raster"], size=(width, height))
    return document


def read_stored_document(raw: str) -> dict[str, Any]:
    """读取数据库中的地图文档：紧凑格式直接返回栅格，不含 cells。"""
    stored = _load(raw)
    if "cells" in stored:
        return stored
    return {key: value for key, value in stored.items() if key != "storage_version"}


def stored_from_public(document: dict[str, Any]) -> str:
    """校验并保存前端提交的紧凑文档（meta + raster）。"""
    width = int(document["width"])
    height = int(document["height"])
    raster = document.get("raster")
    if not isinstance(raster, dict):
        raise AppError(422, "VALIDATION_ERROR", "缺少地图栅格数据")
    RasterGrid.from_payload(raster, width, height, corrupt_code=422)
    return _dump_compact(_meta(document), raster)


def with_cells(document: dict[str, Any]) -> dict[str, Any]:
    """保证文档带有可访问的 cells（兼容只有 raster 的文档）。"""
    if isinstance(document.get("cells"), (list, RasterCells)):
        return document
    raster = document.get("raster")
    if not isinstance(raster, dict):
        return document
    width = int(document["width"])
    height = int(document["height"])
    result = {key: value for key, value in document.items() if key not in {"raster", "storage_version"}}
    result["cells"] = RasterCells(raster=raster, size=(width, height))
    return result


def public_view(document: dict[str, Any]) -> dict[str, Any]:
    """转换为对外传输的紧凑文档：meta + raster，不含 cells。"""
    if "cells" not in document:
        return {key: value for key, value in document.items() if key != "storage_version"}

    width = int(document["width"])
    height = int(document["height"])
    cells = document["cells"]
    if isinstance(cells, RasterCells):
        raster = cells.grid().to_payload()
    else:
        raster = grid_from_cells(width, height, cells).to_payload()
    return {**_meta(document), "raster": raster}


def reidentify_stored_document(raw: str, map_id: str, name: str) -> str:
    """复制项目：只改写元信息，不触碰栅格通道。"""
    stored = _load(raw)
    stored["map_id"] = map_id
    stored["name"] = name
    return json.dumps(stored, ensure_ascii=False, separators=(",", ":"))


def _load(raw: str) -> dict[str, Any]:
    try:
        stored = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AppError(500, "MAP_DATA_CORRUPTED", "地图存储数据不是合法 JSON") from exc
    if not isinstance(stored, dict):
        raise AppError(500, "MAP_DATA_CORRUPTED", "地图存储数据不是合法文档")
    return stored


__all__ = [
    "ENCODING",
    "RasterCells",
    "RasterGrid",
    "TERRAIN_BY_CODE",
    "TERRAIN_CODES",
    "VALUE_SCALE",
    "clamp_value",
    "decode_map_document",
    "encode_map_document",
    "grid_from_cells",
    "public_view",
    "read_stored_document",
    "reidentify_stored_document",
    "stored_from_public",
    "with_cells",
]
