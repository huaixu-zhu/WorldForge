"""地图文档的紧凑存储编码。

API 层始终使用完整 MapDocument；写入数据库的 maps.map_data 使用本模块的
紧凑格式，避免为每个栅格保存冗长的 JSON 对象：

- terrain：每格 1 字节，三级地物编码
- elevation / moisture：每格 2 字节（小端），按 1/10000 量化
- 三个通道分别使用 zlib 压缩后再 base64

解码时还原为与 API 完全一致的 MapDocument，保证接口契约不因存储格式改变。
"""

import base64
import json
import zlib

from app.core.errors import AppError
from app.core.terrain import TERRAIN_CODES as TERRAIN_ENUM

STORAGE_VERSION = "compact-2.0"
ENCODING = "zlib+base64"
VALUE_SCALE = 10_000

# 三级地物按目录顺序编码为 0..59，编码表随目录固定
TERRAIN_CODES = {code: index for index, code in enumerate(TERRAIN_ENUM)}
TERRAIN_BY_CODE = {code: terrain for terrain, code in TERRAIN_CODES.items()}


def _encode_channel(payload: bytes) -> str:
    return base64.b64encode(zlib.compress(payload, level=6)).decode("ascii")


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


def encode_map_document(document: dict) -> str:
    """将完整 MapDocument 字典编码为紧凑 JSON 字符串。"""
    width = int(document["width"])
    height = int(document["height"])
    cells = document["cells"]
    total = width * height

    if len(cells) != total:
        raise AppError(422, "VALIDATION_ERROR", "cells 数量必须等于 width * height")

    terrain = bytearray(total)
    elevation = bytearray(total * 2)
    moisture = bytearray(total * 2)

    for index, cell in enumerate(cells):
        try:
            terrain[index] = TERRAIN_CODES[cell["terrain"]]
            elev = min(VALUE_SCALE, max(0, round(float(cell["elevation"]) * VALUE_SCALE)))
            mois = min(VALUE_SCALE, max(0, round(float(cell["moisture"]) * VALUE_SCALE)))
        except KeyError as exc:
            raise AppError(422, "VALIDATION_ERROR", f"未知地形类型：{cell.get('terrain')}") from exc

        offset = index * 2
        elevation[offset] = elev & 0xFF
        elevation[offset + 1] = (elev >> 8) & 0xFF
        moisture[offset] = mois & 0xFF
        moisture[offset + 1] = (mois >> 8) & 0xFF

    stored = {key: value for key, value in document.items() if key != "cells"}
    stored["storage_version"] = STORAGE_VERSION
    stored["raster"] = {
        "encoding": ENCODING,
        "cell_order": "row_major",
        "value_scale": VALUE_SCALE,
        "terrain": _encode_channel(bytes(terrain)),
        "elevation": _encode_channel(bytes(elevation)),
        "moisture": _encode_channel(bytes(moisture)),
    }

    return json.dumps(stored, ensure_ascii=False, separators=(",", ":"))


def decode_map_document(raw: str) -> dict:
    """将数据库中的紧凑格式还原为完整 MapDocument 字典。"""
    try:
        stored = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AppError(500, "MAP_DATA_CORRUPTED", "地图存储数据不是合法 JSON") from exc

    # 兼容早期直接保存完整 MapDocument 的数据
    if "cells" in stored:
        return stored

    if stored.get("storage_version") != STORAGE_VERSION:
        raise AppError(
            500,
            "MAP_DATA_LEGACY",
            "旧版地形数据不再兼容，请重新生成或重新导入该地图",
        )

    raster = stored.get("raster") or {}
    if raster.get("encoding") != ENCODING:
        raise AppError(500, "MAP_DATA_CORRUPTED", "不支持的地图栅格存储编码")

    width = int(stored["width"])
    height = int(stored["height"])
    total = width * height

    terrain_bytes = _decode_channel(raster.get("terrain", ""), total, "terrain")
    elevation_bytes = _decode_channel(raster.get("elevation", ""), total * 2, "elevation")
    moisture_bytes = _decode_channel(raster.get("moisture", ""), total * 2, "moisture")

    cells = [None] * total
    for index in range(total):
        terrain_code = terrain_bytes[index]
        terrain = TERRAIN_BY_CODE.get(terrain_code)
        if terrain is None:
            raise AppError(500, "MAP_DATA_CORRUPTED", "地图栅格包含未知地形编码")

        offset = index * 2
        elev_value = elevation_bytes[offset] | (elevation_bytes[offset + 1] << 8)
        mois_value = moisture_bytes[offset] | (moisture_bytes[offset + 1] << 8)
        cells[index] = {
            "elevation": elev_value / VALUE_SCALE,
            "moisture": mois_value / VALUE_SCALE,
            "terrain": terrain,
        }

    document = {
        key: value
        for key, value in stored.items()
        if key not in {"raster", "storage_version"}
    }
    document["cells"] = cells
    return document
