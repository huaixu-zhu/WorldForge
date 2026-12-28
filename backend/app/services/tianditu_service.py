"""天地图区域导入：瓦片获取、拼接、像素化与地形分类。

天地图提供的是影像/矢量/晕渲瓦片，不包含真实高程。这里的 elevation 和
terrain 是根据像素颜色与明暗得到的近似分类，仅用于生成可编辑的像素地图。
"""

import asyncio
import base64
import binascii
import math
import uuid
from collections import OrderedDict, deque
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

import httpx
from PIL import Image, ImageFilter

from app.core.config import (
    TIANDITU_KEY,
    TIANDITU_MAX_TILES,
    TIANDITU_REFERER,
    TIANDITU_TILE_SIZE,
)
from app.core.errors import AppError
from app.schemas.map import MapDocument
from app.schemas.tianditu import TiandituImportRequest

LAYER_INFO = {
    "img": {"name": "卫星影像", "attribution": "© 天地图 卫星影像"},
    "vec": {"name": "矢量地图", "attribution": "© 天地图 矢量地图"},
    "ter": {"name": "地形晕渲", "attribution": "© 天地图 地形晕渲"},
}

TILE_CACHE: OrderedDict[tuple[str, int, int, int], tuple[bytes, str]] = OrderedDict()
TILE_CACHE_LIMIT = 256
TILE_HOSTS = tuple(f"t{index}" for index in range(8))
MAX_UPLOAD_BYTES = 8 * 1024 * 1024

DEEP_OCEAN = "water_ocean_deep"
SHALLOW_OCEAN = "water_ocean_shelf"
LAKE = "water_inland_lake_fresh"
OCEAN_TERRAINS = {"water_ocean_deep", "water_ocean_mid", "water_ocean_shelf", "water_ocean_tidal"}


def _utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _require_key() -> str:
    if not TIANDITU_KEY:
        raise AppError(
            503,
            "TIANDITU_NOT_CONFIGURED",
            "天地图服务尚未配置，请在后端设置 TIANDITU_KEY",
        )
    return TIANDITU_KEY


def _tile_url(layer: str, z: int, x: int, y: int) -> str:
    key = _require_key()
    host = TILE_HOSTS[(x + y + z) % len(TILE_HOSTS)]
    return (
        f"https://{host}.tianditu.gov.cn/{layer}_w/wmts"
        "?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
        f"&LAYER={layer}&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles"
        f"&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&tk={key}"
    )


def _tile_headers() -> dict[str, str]:
    """浏览器端 Key 需要白名单域名信息，后端代理时按浏览器请求头携带。"""
    return {
        "Referer": f"{TIANDITU_REFERER}/",
        "Origin": TIANDITU_REFERER,
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0 Safari/537.36"
        ),
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        "Sec-Fetch-Dest": "image",
        "Sec-Fetch-Mode": "no-cors",
        "Sec-Fetch-Site": "cross-site",
    }


async def _fetch_tile(
    client: httpx.AsyncClient, layer: str, z: int, x: int, y: int
) -> tuple[bytes, str]:
    cache_key = (layer, z, x, y)
    cached = TILE_CACHE.get(cache_key)
    if cached is not None:
        TILE_CACHE.move_to_end(cache_key)
        return cached

    response = await client.get(_tile_url(layer, z, x, y), headers=_tile_headers())
    content_type = response.headers.get("content-type", "image/jpeg").split(";")[0]
    if content_type == "image/jpg":
        content_type = "image/jpeg"
    if response.status_code != 200 or not content_type.startswith("image/"):
        raise AppError(
            502,
            "TIANDITU_TILE_ERROR",
            f"天地图瓦片获取失败（HTTP {response.status_code}）",
        )

    content = response.content
    TILE_CACHE[cache_key] = (content, content_type)
    if len(TILE_CACHE) > TILE_CACHE_LIMIT:
        TILE_CACHE.popitem(last=False)
    return content, content_type


async def get_tile(layer: str, z: int, x: int, y: int) -> tuple[bytes, str]:
    if layer not in LAYER_INFO:
        raise AppError(400, "INVALID_BASEMAP", "不支持的天地图底图类型")
    limit = 2**z
    if z < 3 or z > 18 or not (0 <= x < limit and 0 <= y < limit):
        raise AppError(400, "INVALID_TILE", "瓦片坐标不合法")

    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        return await _fetch_tile(client, layer, z, x, y)


def _world_x(lon: float) -> float:
    return (lon + 180.0) / 360.0


def _world_y(lat: float) -> float:
    latitude = max(min(lat, 85.05112878), -85.05112878)
    radians = math.radians(latitude)
    return (1.0 - math.log(math.tan(radians) + 1.0 / math.cos(radians)) / math.pi) / 2.0


def _tile_range(bbox, z: int) -> tuple[int, int, int, int]:
    total = 2**z
    west, south, east, north = bbox.west, bbox.south, bbox.east, bbox.north
    x0 = int(math.floor(_world_x(west) * total))
    x1 = int(math.floor((_world_x(east) - 1e-12) * total))
    y0 = int(math.floor(_world_y(north) * total))
    y1 = int(math.floor((_world_y(south) - 1e-12) * total))
    return (
        max(0, min(total - 1, x0)),
        max(0, min(total - 1, y0)),
        max(0, min(total - 1, x1)),
        max(0, min(total - 1, y1)),
    )


def choose_zoom(bbox, max_tiles: int = TIANDITU_MAX_TILES) -> int:
    """在瓦片数量限制内选择最高可用缩放级别。"""
    for z in range(18, 2, -1):
        x0, y0, x1, y1 = _tile_range(bbox, z)
        if (x1 - x0 + 1) * (y1 - y0 + 1) <= max_tiles:
            return z
    return 3


def _crop_box(bbox, z: int, x0: int, y0: int) -> tuple[int, int, int, int]:
    scale = TIANDITU_TILE_SIZE * (2**z)
    left = _world_x(bbox.west) * scale - x0 * TIANDITU_TILE_SIZE
    right = _world_x(bbox.east) * scale - x0 * TIANDITU_TILE_SIZE
    top = _world_y(bbox.north) * scale - y0 * TIANDITU_TILE_SIZE
    bottom = _world_y(bbox.south) * scale - y0 * TIANDITU_TILE_SIZE
    return (round(left), round(top), round(right), round(bottom))


def plan_region(bbox, max_tiles: int = TIANDITU_MAX_TILES) -> dict[str, Any]:
    """计算拼接所需的缩放级别、瓦片范围与裁剪偏移，不访问天地图。

    浏览器出口 IP 不受限制，线上由前端按此计划拉取瓦片，再交给后端分类。
    """
    z = choose_zoom(bbox, max_tiles)
    x0, y0, x1, y1 = _tile_range(bbox, z)
    left, top, right, bottom = _crop_box(bbox, z, x0, y0)
    return {
        "zoom": z,
        "tile_size": TIANDITU_TILE_SIZE,
        "tile_range": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
        "crop": {"left": left, "top": top, "right": right, "bottom": bottom},
        "tile_count": (x1 - x0 + 1) * (y1 - y0 + 1),
    }


def load_uploaded_image(data: str) -> Image.Image:
    """解析前端上传的 data URL 或 base64 图片。"""
    payload = data.strip()
    if payload.startswith("data:"):
        _, _, payload = payload.partition(",")
    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        raise AppError(400, "INVALID_IMAGE", "图像数据不是合法的 base64")
    if not raw:
        raise AppError(400, "INVALID_IMAGE", "图像数据为空")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise AppError(400, "INVALID_IMAGE", "图像数据超过 8 MB 上限")
    try:
        image = Image.open(BytesIO(raw)).convert("RGB")
    except Exception:
        raise AppError(400, "INVALID_IMAGE", "图像数据无法解析为图片")
    if image.width < 1 or image.height < 1:
        raise AppError(400, "INVALID_IMAGE", "图像尺寸不合法")
    return image


async def _stitch_region(
    basemap: str, bbox, width: int, height: int
) -> tuple[Image.Image, int]:
    z = choose_zoom(bbox)
    x0, y0, x1, y1 = _tile_range(bbox, z)
    canvas = Image.new(
        "RGB", ((x1 - x0 + 1) * TIANDITU_TILE_SIZE, (y1 - y0 + 1) * TIANDITU_TILE_SIZE)
    )
    semaphore = asyncio.Semaphore(8)

    async with httpx.AsyncClient(timeout=25, follow_redirects=True) as client:
        async def load(tx: int, ty: int):
            async with semaphore:
                content, _ = await _fetch_tile(client, basemap, z, tx, ty)
            tile = Image.open(BytesIO(content)).convert("RGB")
            return tx, ty, tile

        tasks = [
            load(tx, ty)
            for ty in range(y0, y1 + 1)
            for tx in range(x0, x1 + 1)
        ]
        for tx, ty, tile in await asyncio.gather(*tasks):
            canvas.paste(tile, ((tx - x0) * TIANDITU_TILE_SIZE, (ty - y0) * TIANDITU_TILE_SIZE))

    box = _crop_box(bbox, z, x0, y0)
    cropped = canvas.crop(box)
    if cropped.width < 1 or cropped.height < 1:
        raise AppError(400, "INVALID_REGION", "框选区域过小，请重新选择")
    return cropped.resize((width, height), Image.Resampling.LANCZOS), z


def _pixel_terrain(r: int, g: int, b: int, basemap: str) -> tuple[str, float, float]:
    """按分类表把影像像素近似归入三级地物。"""
    maximum = max(r, g, b)
    minimum = min(r, g, b)
    brightness = maximum / 255.0
    saturation = (maximum - minimum) / maximum if maximum else 0.0

    # 1 水域：按蓝色亮度区分深海、中上层、大陆架与潮间带
    if b > 55 and b > r * 1.12 and b > g * 1.03 and saturation > 0.1:
        if brightness < 0.34:
            return "water_ocean_deep", 0.12, 0.95
        if brightness < 0.5:
            return "water_ocean_mid", 0.18, 0.95
        if brightness < 0.62:
            return "water_ocean_shelf", 0.24, 0.92
        return "water_ocean_tidal", 0.29, 0.9

    if basemap == "ter":
        elevation = min(0.96, 0.3 + brightness * 0.65)
        if elevation > 0.9:
            return "land_mountain_bare_rock", elevation, 0.25
        if elevation > 0.86:
            return "land_mountain_high", elevation, 0.35
        if elevation > 0.74:
            return "land_mountain_mid", elevation, 0.45
        if elevation > 0.6:
            return "land_hill_high", elevation, 0.46
        if saturation > 0.16 and g >= b:
            return "land_forest_mixed", elevation, 0.76
        if saturation > 0.12:
            return "land_flat_steppe", elevation, 0.38
        return "land_flat_dry_farmland", elevation, 0.45

    green = g - max(r, b)
    if green > 12 and brightness < 0.46:
        return "land_forest_conifer", 0.68, 0.7
    if green > 10 and brightness < 0.55:
        return "land_forest_broadleaf", 0.55, 0.8
    if green > 6 and saturation > 0.13:
        return "land_forest_mixed", 0.62, 0.76

    if r > 150 and r > g * 1.06 and r > b * 1.18 and brightness > 0.5:
        return "land_desert_sandy", 0.4, 0.1
    if brightness > 0.9 and saturation < 0.1:
        return "land_cold_snow", 0.92, 0.35
    if brightness > 0.84 and saturation < 0.12:
        return "land_cold_glacier", 0.95, 0.3
    if brightness > 0.66 and saturation < 0.14:
        return "land_mountain_high", 0.9, 0.35
    if brightness > 0.54 and saturation < 0.1:
        return "land_mountain_mid", 0.82, 0.45
    if brightness > 0.44 and saturation < 0.12:
        return "urban_residential_general", 0.5, 0.45
    if brightness < 0.22:
        return "land_flat_dry_farmland", 0.45, 0.45
    if saturation < 0.2 and brightness < 0.42:
        return "land_hill_shrub", 0.6, 0.34
    if saturation < 0.24 and brightness < 0.5:
        return "land_desert_gravel", 0.45, 0.12
    return "land_flat_dry_farmland", 0.45, 0.45


def classify_image(image: Image.Image, basemap: str) -> list[dict[str, Any]]:
    """把拼接后的底图转换为行优先的 cells。"""
    image = image.convert("RGB").filter(ImageFilter.GaussianBlur(0.8))
    width, height = image.size
    pixels = list(image.getdata())
    cells: list[dict[str, Any]] = []
    water_mask: set[int] = set()

    for index, (r, g, b) in enumerate(pixels):
        terrain, elevation, moisture = _pixel_terrain(r, g, b, basemap)
        cells.append(
            {
                "elevation": round(elevation, 4),
                "moisture": round(moisture, 4),
                "terrain": terrain,
            }
        )
        if terrain in OCEAN_TERRAINS:
            water_mask.add(index)

    # 只有与地图边界连通的水体算海洋；内部封闭水体改成湖泊。
    ocean_water: set[int] = set()
    queue = deque()
    for index in water_mask:
        x, y = index % width, index // width
        if x in (0, width - 1) or y in (0, height - 1):
            ocean_water.add(index)
            queue.append(index)

    while queue:
        index = queue.popleft()
        x, y = index % width, index // width
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height:
                neighbor = ny * width + nx
                if neighbor in water_mask and neighbor not in ocean_water:
                    ocean_water.add(neighbor)
                    queue.append(neighbor)

    for index in water_mask - ocean_water:
        cells[index]["terrain"] = LAKE
        cells[index]["elevation"] = 0.18
        cells[index]["moisture"] = 1.0

    return cells


def _layers() -> list[dict[str, Any]]:
    return [
        {
            "id": "layer-terrain",
            "name": "地物栅格",
            "type": "terrain",
            "visible": True,
            "locked": False,
            "opacity": 1.0,
            "sort_order": 0,
        },
        {
            "id": "layer-water",
            "name": "水文",
            "type": "water",
            "visible": True,
            "locked": False,
            "opacity": 1.0,
            "sort_order": 1,
        },
        {
            "id": "layer-annotation",
            "name": "标注",
            "type": "annotation",
            "visible": True,
            "locked": False,
            "opacity": 1.0,
            "sort_order": 2,
        },
        {
            "id": "layer-custom",
            "name": "自定义矢量",
            "type": "custom",
            "visible": True,
            "locked": False,
            "opacity": 1.0,
            "sort_order": 3,
        },
    ]


async def build_document(payload: TiandituImportRequest) -> dict[str, Any]:
    bbox = payload.bbox
    if payload.image:
        # 前端已把瓦片拼接并缩放好，后端只做像素分类，不访问天地图
        image = load_uploaded_image(payload.image)
        if image.size != (payload.width, payload.height):
            image = image.resize((payload.width, payload.height), Image.Resampling.LANCZOS)
        zoom = payload.zoom or choose_zoom(bbox)
    else:
        _require_key()
        image, zoom = await _stitch_region(payload.basemap, bbox, payload.width, payload.height)
    cells = classify_image(image, payload.basemap)
    name = payload.name or f"天地图区域 {bbox.west:.3f},{bbox.south:.3f}"

    document = {
        "schema_version": "1.0",
        "map_id": str(uuid.uuid4()),
        "name": name[:80],
        "width": payload.width,
        "height": payload.height,
        "coordinate_system": {
            "type": "grid",
            "origin": "top_left",
            "x_direction": "right",
            "y_direction": "down",
            "cell_order": "row_major",
        },
        "generation": {
            "mode": "imported",
            "seed": None,
            "generator_version": "tianditu-1.0",
            "parameters": {},
            "source": {
                "provider": "tianditu",
                "bbox": [bbox.west, bbox.south, bbox.east, bbox.north],
                "zoom": zoom,
                "basemap": payload.basemap,
                "attribution": LAYER_INFO[payload.basemap]["attribution"],
                "imported_at": _utc_now(),
            },
        },
        "cells": cells,
        "layers": _layers(),
        "features": [],
        "style": {"name": "pixel", "version": "1.0"},
    }
    # 与保存接口共用同一套结构校验，避免生成非法文档。
    MapDocument.model_validate(document)
    return document


def status() -> dict[str, Any]:
    return {
        "configured": bool(TIANDITU_KEY),
        "provider": "tianditu",
        # 浏览器端 Key 由天地图按前端用途发放，靠域名白名单防滥用；
        # 线上后端出口 IP 会被拦截，因此前端需要它直连瓦片。
        "browser_key": TIANDITU_KEY,
        "max_tiles": TIANDITU_MAX_TILES,
        "basemaps": [
            {"value": key, "label": info["name"], "attribution": info["attribution"]}
            for key, info in LAYER_INFO.items()
        ],
    }
