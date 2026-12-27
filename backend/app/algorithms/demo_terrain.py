"""编辑器联调用的演示地图数据生成。

注意：这不是 V1.0 最终的随机地图生成算法。噪声、参数映射与可复现规则会在
后续生成阶段独立实现；这里仅提供结构合法、种子可复现的 MapDocument，
用于验证 PixiJS 渲染、缩放、拖动与坐标换算。

数据结构严格遵循 docs/DATABASE.md 中的 MapDocument 约定。
"""

import json
import math
import random
from functools import lru_cache

MAX_TOTAL_CELLS = 262_144

DEEP_OCEAN = "deep_ocean"
SHALLOW_OCEAN = "shallow_ocean"
PLAIN = "plain"
HILL = "hill"
MOUNTAIN = "mountain"
HIGH_MOUNTAIN = "high_mountain"
FOREST = "forest"
GRASSLAND = "grassland"
DESERT = "desert"
SNOW = "snow"
LAKE = "lake"

LAND_TERRAINS = {PLAIN, HILL, MOUNTAIN, HIGH_MOUNTAIN, FOREST, GRASSLAND, DESERT, SNOW}
WATER_TERRAINS = {DEEP_OCEAN, SHALLOW_OCEAN, LAKE}

RIVER_NAMES = ("青河", "灰水河", "长歌河", "雾溪")


def _build_noise_sampler(seed, offset=0):
    """构建多倍频值噪声采样器，采样输入为 0–1 的归一化坐标。"""
    rng = random.Random(seed + offset)
    octaves = []
    for size, weight in ((4, 0.42), (8, 0.28), (16, 0.18), (32, 0.12)):
        grid = [[rng.random() for _ in range(size + 1)] for _ in range(size + 1)]
        octaves.append((size, weight, grid))

    def sample(u, v):
        total = 0.0
        for size, weight, grid in octaves:
            fx = u * size
            fy = v * size
            x0 = int(fx)
            y0 = int(fy)
            if x0 >= size:
                x0 = size - 1
                tx = 1.0
            else:
                tx = fx - x0
            if y0 >= size:
                y0 = size - 1
                ty = 1.0
            else:
                ty = fy - y0
            sx = tx * tx * (3 - 2 * tx)
            sy = ty * ty * (3 - 2 * ty)
            row0 = grid[y0]
            row1 = grid[y0 + 1]
            top = row0[x0] + (row0[x0 + 1] - row0[x0]) * sx
            bottom = row1[x0] + (row1[x0 + 1] - row1[x0]) * sx
            total += weight * (top + (bottom - top) * sy)
        return total

    return sample


def _classify_terrain(elevation, moisture, sea_level=0.30, mountain_level=0.74, forest_level=0.66):
    if elevation < sea_level:
        return DEEP_OCEAN
    if elevation < sea_level + 0.075:
        return SHALLOW_OCEAN
    if elevation > mountain_level + 0.12:
        return HIGH_MOUNTAIN
    if elevation > mountain_level:
        return MOUNTAIN
    if elevation > mountain_level - 0.125:
        return HILL
    if moisture > forest_level:
        return FOREST
    if moisture < 0.24:
        return DESERT
    if moisture > 0.52:
        return GRASSLAND
    return PLAIN


def _build_default_layers():
    return [
        {"id": "layer-terrain", "name": "地形", "type": "terrain", "visible": True, "locked": False, "opacity": 1.0, "sort_order": 0},
        {"id": "layer-water", "name": "水文", "type": "water", "visible": True, "locked": False, "opacity": 1.0, "sort_order": 1},
        {"id": "layer-ecology", "name": "生态", "type": "ecology", "visible": True, "locked": False, "opacity": 1.0, "sort_order": 2},
        {"id": "layer-annotation", "name": "标注", "type": "annotation", "visible": True, "locked": False, "opacity": 1.0, "sort_order": 3},
    ]


def _trace_river(heights, terrains, width, height, start_x, start_y, max_steps=240):
    """从起点沿最低邻格向下游走，遇到水域或无法下降时停止。"""
    x, y = start_x, start_y
    path = [(x, y)]
    visited = {(x, y)}

    for _ in range(max_steps):
        if terrains[y][x] in WATER_TERRAINS:
            break

        best = None
        best_height = heights[y][x]
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx = x + dx
                ny = y + dy
                if nx < 0 or ny < 0 or nx >= width or ny >= height:
                    continue
                if (nx, ny) in visited:
                    continue
                if heights[ny][nx] < best_height:
                    best = (nx, ny)
                    best_height = heights[ny][nx]

        if best is None:
            break

        x, y = best
        visited.add((x, y))
        path.append((x, y))
        if terrains[y][x] in WATER_TERRAINS:
            break

    return path


def _build_features(heights, terrains, width, height, seed, river_count=2):
    """生成少量河流与一个城市标记，便于验证矢量要素渲染。"""
    rng = random.Random(seed + 37)
    features = []

    candidates = []
    for y in range(height):
        row = terrains[y]
        for x in range(width):
            if row[x] in LAND_TERRAINS and heights[y][x] > 0.66:
                candidates.append((heights[y][x], x, y))
    candidates.sort(reverse=True)
    rng.shuffle(candidates[: max(1, len(candidates) // 3)])

    used_points = []
    min_gap = max(12, width // 5)

    for _, start_x, start_y in candidates:
        if len(features) >= river_count:
            break
        if any((start_x - px) ** 2 + (start_y - py) ** 2 < min_gap**2 for px, py in used_points):
            continue
        path = _trace_river(heights, terrains, width, height, start_x, start_y)
        if len(path) < 8:
            continue
        used_points.append((start_x, start_y))
        order = len(features) + 1
        features.append(
            {
                "id": f"feature-river-{order:03d}",
                "type": "river",
                "name": RIVER_NAMES[(order - 1) % len(RIVER_NAMES)],
                "layer_id": "layer-water",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[x, y] for x, y in path],
                },
                "properties": {
                    "river_order": order,
                    "length_cells": len(path),
                    "flow_direction": "start_to_end",
                },
            }
        )

    marker = _find_coastal_cell(terrains, width, height)
    if marker:
        features.append(
            {
                "id": "feature-marker-001",
                "type": "marker",
                "name": "白港",
                "layer_id": "layer-annotation",
                "geometry": {"type": "Point", "coordinates": [marker]},
                "properties": {"kind": "港口城市", "population": "—"},
            }
        )

    return features


def _find_coastal_cell(terrains, width, height):
    margin = 4
    for y in range(margin, height - margin):
        row = terrains[y]
        for x in range(margin, width - margin):
            if row[x] not in LAND_TERRAINS:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx = x + dx
                ny = y + dy
                if 0 <= nx < width and 0 <= ny < height and terrains[ny][nx] == SHALLOW_OCEAN:
                    return [x, y]
    return None


DEFAULT_GENERATION = {
    "continent_count": 2,
    "ocean_ratio": 0.55,
    "mountain_density": 0.18,
    "forest_density": 0.35,
    "river_count": 2,
    "lake_count": 0,
}

# AI 可用的南北区域倾向：地形 -> (海拔增量, 湿度增量)
REGIONAL_BIAS = {
    MOUNTAIN: (0.24, -0.04),
    HIGH_MOUNTAIN: (0.32, -0.03),
    HILL: (0.12, 0.0),
    FOREST: (-0.03, 0.26),
    GRASSLAND: (-0.02, 0.12),
    DESERT: (0.02, -0.28),
    SNOW: (0.2, 0.02),
}


def _clamp01(value):
    return min(1.0, max(0.0, value))


def _apply_lakes(cells, terrains, heights, width, height, lake_count, seed):
    """在低海拔内陆区域生成若干小湖泊，便于查询与地图展示。"""
    if lake_count <= 0:
        return

    rng = random.Random(seed + 811)
    created = 0
    attempts = 0
    max_attempts = max(80, lake_count * 80)

    while created < lake_count and attempts < max_attempts:
        attempts += 1
        x = rng.randrange(2, max(3, width - 2))
        y = rng.randrange(2, max(3, height - 2))
        index = y * width + x
        if terrains[y][x] not in LAND_TERRAINS or not (0.36 <= heights[y][x] <= 0.62):
            continue

        touched = False
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                nx = x + dx
                ny = y + dy
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                if terrains[ny][nx] not in LAND_TERRAINS:
                    continue
                terrains[ny][nx] = LAKE
                heights[ny][nx] = 0.3
                cells[ny * width + nx] = {
                    "elevation": 0.3,
                    "moisture": 0.8,
                    "terrain": LAKE,
                }
                touched = True
        if touched:
            created += 1


def _build_document(width, height, seed, mode, name="演示地图", parameters=None):
    params = {**DEFAULT_GENERATION, **(parameters or {})}
    generation = {
        "mode": mode,
        "seed": None if mode == "blank" else seed,
        "generator_version": None if mode == "blank" else "demo-1.0",
        "parameters": params,
    }

    document = {
        "schema_version": "1.0",
        "map_id": f"demo-{seed}-{width}x{height}",
        "name": name,
        "width": width,
        "height": height,
        "coordinate_system": {
            "type": "grid",
            "origin": "top_left",
            "x_direction": "right",
            "y_direction": "down",
            "cell_order": "row_major",
        },
        "generation": generation,
        "cells": [],
        "layers": _build_default_layers(),
        "features": [],
        "style": {"name": "fantasy", "version": "1.0"},
    }

    if mode == "blank":
        document["cells"] = [
            {"elevation": 0.5, "moisture": 0.5, "terrain": PLAIN}
            for _ in range(width * height)
        ]
        return document

    ocean_ratio = max(0.2, min(0.85, float(params.get("ocean_ratio", 0.55))))
    mountain_density = max(0.0, min(0.6, float(params.get("mountain_density", 0.18))))
    forest_density = max(0.0, min(1.0, float(params.get("forest_density", 0.35))))
    continent_count = max(1, min(8, int(params.get("continent_count", 2))))
    north_terrain = params.get("north_terrain")
    south_terrain = params.get("south_terrain")

    sea_level = 0.30 + (ocean_ratio - 0.55) * 0.25
    mountain_level = 0.74 - (mountain_density - 0.18) * 0.45
    forest_level = 0.66 - (forest_density - 0.35) * 0.45
    mask_factor = min(1.6, max(0.8, 1.12 + (continent_count - 2) * 0.07))

    elevation_sample = _build_noise_sampler(seed)
    moisture_sample = _build_noise_sampler(seed, offset=977)

    cells = []
    heights = []
    terrains = []

    for y in range(height):
        v = y / max(1, height - 1)
        north_factor = max(0.0, (0.5 - v) / 0.5)
        south_factor = max(0.0, (v - 0.5) / 0.5)
        height_row = []
        terrain_row = []
        for x in range(width):
            u = x / max(1, width - 1)
            nx = u * 2 - 1
            ny = v * 2 - 1
            distance = math.sqrt(nx * nx + ny * ny)
            mask = max(0.0, 1.0 - distance * distance * mask_factor)

            elevation = elevation_sample(u, v) * 0.74 + mask * 0.44 - 0.07
            elevation = _clamp01(elevation)
            moisture = moisture_sample(u, v) * 0.82 + mask * 0.12 + 0.04
            moisture = _clamp01(moisture)

            if elevation >= sea_level + 0.04:
                for factor, bias_terrain in (
                    (north_factor, north_terrain),
                    (south_factor, south_terrain),
                ):
                    bias = REGIONAL_BIAS.get(bias_terrain)
                    if bias and factor > 0:
                        elevation = _clamp01(elevation + bias[0] * factor)
                        moisture = _clamp01(moisture + bias[1] * factor)

            terrain = _classify_terrain(
                elevation,
                moisture,
                sea_level=sea_level,
                mountain_level=mountain_level,
                forest_level=forest_level,
            )
            height_row.append(elevation)
            terrain_row.append(terrain)
            cells.append(
                {
                    "elevation": round(elevation, 4),
                    "moisture": round(moisture, 4),
                    "terrain": terrain,
                }
            )

        heights.append(height_row)
        terrains.append(terrain_row)

    _apply_lakes(
        cells,
        terrains,
        heights,
        width,
        height,
        int(params.get("lake_count", 0)),
        seed,
    )

    document["cells"] = cells
    document["features"] = _build_features(
        heights,
        terrains,
        width,
        height,
        seed,
        river_count=int(params.get("river_count", 2)),
    )
    return document


@lru_cache(maxsize=6)
def build_demo_map_document(width, height, seed, mode="random"):
    """按尺寸与种子返回确定性的演示地图文档。"""
    if width * height > MAX_TOTAL_CELLS:
        raise ValueError("地图总格数不得超过 262,144")
    return _build_document(width, height, seed, mode)


@lru_cache(maxsize=6)
def build_parameterized_map_document(width, height, seed, mode, parameters_key):
    """按显式参数生成地图，用于创建页与 AI 生成工具。"""
    if width * height > MAX_TOTAL_CELLS:
        raise ValueError("地图总格数不得超过 262,144")
    parameters = json.loads(parameters_key)
    return _build_document(width, height, seed, mode, parameters=parameters)

