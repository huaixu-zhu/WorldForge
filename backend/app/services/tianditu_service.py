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
from PIL import Image, ImageChops, ImageFilter

from app.core.config import (
    TIANDITU_KEY,
    TIANDITU_MAX_TILES,
    TIANDITU_REFERER,
    TIANDITU_TILE_SIZE,
)
from app.core.errors import AppError
from app.schemas.map import CompactMapDocument
from app.schemas.tianditu import TiandituImportRequest
from app.services.map_storage import RasterGrid, clamp_value, terrain_code_of

LAYER_INFO = {
    "img": {"name": "卫星影像", "attribution": "© 天地图 卫星影像"},
    "vec": {"name": "矢量地图", "attribution": "© 天地图 矢量地图"},
    "ter": {"name": "地形晕渲", "attribution": "© 天地图 地形晕渲"},
}

TILE_CACHE: OrderedDict[tuple[str, int, int, int], tuple[bytes, str]] = OrderedDict()
TILE_CACHE_LIMIT = 256
TILE_HOSTS = tuple(f"t{index}" for index in range(8))
MAX_UPLOAD_BYTES = 8 * 1024 * 1024

LAKE = "water_inland_lake_fresh"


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


def _rgb_stats(r: int, g: int, b: int) -> tuple[float, float]:
    maximum = max(r, g, b)
    minimum = min(r, g, b)
    brightness = maximum / 255.0
    saturation = (maximum - minimum) / maximum if maximum else 0.0
    return brightness, saturation


def _texture_map(image: Image.Image) -> list[int]:
    """局部粗糙度：水域通常平滑，植被、城镇和裸地纹理更明显。"""
    gray = image.convert("L")
    local_mean = gray.filter(ImageFilter.BoxBlur(2))
    difference = ImageChops.difference(gray, local_mean)
    return list(difference.filter(ImageFilter.BoxBlur(1)).getdata())


def _water_level(r: int, g: int, b: int, basemap: str, texture: int) -> int:
    """
    水域置信度：2 为明确水体，1 为可疑水体，0 为陆地。
    可疑水体只有与明确水体相连时才保留，用于补齐浑浊浅水和岸边混合像素。
    """
    brightness, saturation = _rgb_stats(r, g, b)
    blue_gap = b - r
    teal_gap = b - g

    if basemap == "vec":
        # 矢量底图的水面是浅青色，道路与建筑是灰白色
        if b >= 110 and blue_gap >= 12 and b >= g + 2 and 0.06 <= saturation <= 0.6:
            return 2
        return 0

    if b < 20:
        # 接近黑色的深水；森林暗部通常绿大于蓝
        if blue_gap >= 4 and teal_gap >= -4:
            return 2
        return 0

    # 明确的蓝色或青色水体：深海、湖泊、水库
    if blue_gap >= 14 and teal_gap >= 6 and saturation >= 0.22:
        return 2

    # 青色或偏绿的浑浊水体：浅海、河口、富营养化湖泊
    if (
        18 <= blue_gap
        and -14 <= teal_gap <= 8
        and 0.24 <= brightness <= 0.68
        and saturation >= 0.16
        and texture <= 8
    ):
        return 2

    # 可疑水体：浑浊度高、与陆地对比弱，需要依赖相邻水体确认
    if (
        10 <= blue_gap
        and teal_gap >= -10
        and saturation >= 0.15
        and brightness <= 0.7
        and texture <= 14
    ):
        return 1

    return 0


def _pixel_terrain(
    r: int, g: int, b: int, basemap: str, texture: int = 0
) -> tuple[str, float, float]:
    """把非水域像素归入三级地物。水域在 classify_image 中统一处理。"""
    brightness, saturation = _rgb_stats(r, g, b)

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

    # 沙地偏红且明显比绿、蓝都高，需要先于植被规则判断
    if r >= 150 and r > g + 15 and r > b + 22 and brightness > 0.5:
        return "land_desert_sandy", 0.4, 0.1

    green_index = g - (r + b) / 2
    if green_index > 22 and g > b + 15:
        # 深绿且偏暗的是森林，亮绿多为草地、水田或农田
        if brightness <= 0.32:
            return "land_forest_conifer", 0.68, 0.7
        if brightness <= 0.46:
            return "land_forest_broadleaf", 0.55, 0.8
        if brightness <= 0.6:
            return "land_forest_mixed", 0.62, 0.76
        if brightness <= 0.72:
            return "land_flat_meadow", 0.44, 0.62
        return "land_flat_paddy", 0.4, 0.72

    if green_index > 12 and g > b + 10:
        if brightness > 0.62:
            return "land_flat_meadow", 0.45, 0.6
        return "land_flat_steppe", 0.46, 0.38

    if r >= 150 and r > g + 8 and r > b + 22 and brightness > 0.5:
        return "land_desert_sandy", 0.4, 0.1
    if brightness > 0.92 and saturation < 0.07:
        return "land_cold_snow", 0.92, 0.35
    if brightness > 0.84 and saturation < 0.1:
        return "land_cold_glacier", 0.95, 0.3
    if brightness > 0.68 and saturation < 0.13:
        return "land_mountain_high", 0.9, 0.35
    if brightness > 0.56 and saturation < 0.09 and texture < 7:
        return "land_mountain_mid", 0.82, 0.45
    if brightness > 0.42 and saturation < 0.11:
        # 灰色且纹理明显更可能是城镇建成区
        if texture >= 7:
            return "urban_residential_general", 0.5, 0.45
        return "land_hill_shrub", 0.6, 0.34
    if brightness < 0.22:
        return "land_flat_dry_farmland", 0.45, 0.45
    if saturation < 0.2 and brightness < 0.42:
        return "land_hill_shrub", 0.6, 0.34
    if saturation < 0.24 and brightness < 0.5:
        return "land_desert_gravel", 0.45, 0.12
    return "land_flat_dry_farmland", 0.45, 0.45


def _water_terrain(brightness: float) -> tuple[str, float, float]:
    if brightness < 0.34:
        return "water_ocean_deep", 0.12, 0.95
    if brightness < 0.5:
        return "water_ocean_mid", 0.18, 0.95
    if brightness < 0.62:
        return "water_ocean_shelf", 0.24, 0.92
    return "water_ocean_tidal", 0.29, 0.9


def _grow_water_mask(
    mask: list[bool],
    weak_mask: list[bool],
    width: int,
    height: int,
    max_distance: int = 2,
) -> list[bool]:
    """
    从明确水体出发，沿 8 邻域吞并相连的可疑水体。
    限制最多扩展两格，既能补齐浑浊水与岸边混合像素，又不会把大片深色农田连成水面。
    """
    queue = deque((index, 0) for index, flag in enumerate(mask) if flag)
    while queue:
        index, distance = queue.popleft()
        if distance >= max_distance:
            continue
        x, y = index % width, index // width
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                neighbor = ny * width + nx
                if weak_mask[neighbor] and not mask[neighbor]:
                    mask[neighbor] = True
                    queue.append((neighbor, distance + 1))
    return mask


def _clean_water_mask(raw_mask: list[bool], width: int, height: int) -> list[bool]:
    """闭运算修补岸边混合像素造成的水体缺口，不扩张整体水岸。"""
    mask = Image.new("L", (width, height))
    mask.putdata([255 if flag else 0 for flag in raw_mask])
    mask = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    return [value >= 128 for value in mask.getdata()]


def _refine_water_mask(mask: list[bool], width: int, height: int) -> list[bool]:
    """去除孤立噪点，并填平被误判为陆地的水域内部小孔。"""
    total = width * height
    visited = [False] * total
    min_component = 3

    for start in range(total):
        if not mask[start] or visited[start]:
            continue
        component: list[int] = []
        stack = [start]
        visited[start] = True
        while stack:
            index = stack.pop()
            component.append(index)
            x, y = index % width, index // width
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                neighbor = ny * width + nx
                if mask[neighbor] and not visited[neighbor]:
                    visited[neighbor] = True
                    stack.append(neighbor)
        if len(component) < min_component:
            for index in component:
                mask[index] = False

    promote: list[int] = []
    for index in range(total):
        if mask[index]:
            continue
        x, y = index % width, index // width
        water_neighbors = 0
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height and mask[ny * width + nx]:
                water_neighbors += 1
        if water_neighbors >= 4:
            promote.append(index)
    for index in promote:
        mask[index] = True

    return mask


def _ocean_mask(mask: list[bool], width: int, height: int) -> set[int]:
    """
    判断海洋连通水域：占据地图较大比例，或同时接触两条以上边界。
    只擦到一条边界的水体更可能是内陆河流或湖泊，不再一律当作海洋。
    """
    total = width * height
    visited = [False] * total
    ocean: set[int] = set()

    for start in range(total):
        if not mask[start] or visited[start]:
            continue
        component: list[int] = []
        borders: set[int] = set()
        stack = [start]
        visited[start] = True
        while stack:
            index = stack.pop()
            component.append(index)
            x, y = index % width, index // width
            if x == 0:
                borders.add(0)
            if y == 0:
                borders.add(1)
            if x == width - 1:
                borders.add(2)
            if y == height - 1:
                borders.add(3)
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                neighbor = ny * width + nx
                if mask[neighbor] and not visited[neighbor]:
                    visited[neighbor] = True
                    stack.append(neighbor)

        if len(borders) >= 2 or len(component) >= total * 0.35:
            ocean.update(component)

    return ocean


def classify_grid(
    image: Image.Image,
    basemap: str,
    water_hint: Image.Image | None = None,
) -> RasterGrid:
    """
    把拼接后的底图转换为紧凑栅格通道，避免为每格创建字典。
    water_hint 为同范围的天地图矢量底图，用于提供准确的水系边界，
    可显著减少卫星影像中深色农田、阴影被误判为水体的情况。
    """
    image = image.convert("RGB").filter(ImageFilter.GaussianBlur(0.8))
    width, height = image.size
    pixels = list(image.getdata())
    texture_values = _texture_map(image)

    raw_levels = [
        _water_level(r, g, b, basemap, texture_values[index])
        for index, (r, g, b) in enumerate(pixels)
    ]

    hint_mask: list[bool] | None = None
    if water_hint is not None:
        hint = water_hint.convert("RGB")
        if hint.size != (width, height):
            hint = hint.resize((width, height), Image.Resampling.LANCZOS)
        hint_mask = [
            _water_level(r, g, b, "vec", 0) >= 2 for r, g, b in hint.getdata()
        ]

    if hint_mask is None:
        strong_mask = [level >= 2 for level in raw_levels]
        weak_mask = [level >= 1 for level in raw_levels]
    else:
        # 有矢量水系时以它为主；影像中只有较亮的明确水体才额外保留，
        # 避免低分辨率下深色农田被当成水面。
        strong_mask = []
        weak_mask = []
        for index in range(width * height):
            brightness, _ = _rgb_stats(*pixels[index])
            strong_mask.append(
                hint_mask[index] or (raw_levels[index] >= 2 and brightness >= 0.35)
            )
            weak_mask.append(hint_mask[index] or raw_levels[index] >= 1)

    grown_mask = _grow_water_mask(strong_mask, weak_mask, width, height)
    water_mask = _refine_water_mask(
        _clean_water_mask(grown_mask, width, height), width, height
    )
    ocean = _ocean_mask(water_mask, width, height)

    grid = RasterGrid(width, height)
    terrain_channel = grid.terrain
    elevation_channel = grid.elevation
    moisture_channel = grid.moisture

    for index, (r, g, b) in enumerate(pixels):
        if water_mask[index]:
            if index in ocean:
                brightness, _ = _rgb_stats(r, g, b)
                terrain, elevation, moisture = _water_terrain(brightness)
            else:
                terrain, elevation, moisture = LAKE, 0.18, 1.0
        else:
            terrain, elevation, moisture = _pixel_terrain(
                r, g, b, basemap, texture_values[index]
            )
        terrain_channel[index] = terrain_code_of(terrain)
        elevation_channel[index] = clamp_value(elevation)
        moisture_channel[index] = clamp_value(moisture)

    return grid


def classify_image(
    image: Image.Image,
    basemap: str,
    water_hint: Image.Image | None = None,
) -> list[dict[str, Any]]:
    """逐格列表视图：保留给测试与调试，正式导入走 classify_grid。"""
    return list(classify_grid(image, basemap, water_hint).cells())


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

    water_hint = None
    if payload.mask_image:
        water_hint = load_uploaded_image(payload.mask_image)
    elif not payload.image and payload.basemap != "vec":
        # 本地开发走后端代理时，额外拉取同范围矢量底图提取水系边界
        try:
            water_hint, _ = await _stitch_region(
                "vec", bbox, payload.width, payload.height
            )
        except Exception:
            water_hint = None
    grid = classify_grid(image, payload.basemap, water_hint)
    water_mask_used = water_hint is not None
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
                "water_mask": "vec" if water_mask_used else "image",
                "attribution": LAYER_INFO[payload.basemap]["attribution"],
                "imported_at": _utc_now(),
            },
        },
        "raster": grid.to_payload(),
        "layers": _layers(),
        "features": [],
        "style": {"name": "pixel", "version": "1.0"},
    }
    # 与保存接口共用同一套结构校验，避免生成非法文档。
    CompactMapDocument.model_validate(document)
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
