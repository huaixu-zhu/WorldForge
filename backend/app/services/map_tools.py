"""AI 可调用的地图工具：所有地图修改必须经过这里。

工具只操作传入的 MapDocument，不直接读写数据库；AI 返回的参数会先经过
Pydantic 校验，通过后才执行。破坏性工具由上层在用户确认后调用。
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, ValidationError, model_validator

from app.schemas.map import MapDocument

MAX_TOTAL_CELLS = 262_144

LAND_TERRAIN = Literal[
    "plain",
    "hill",
    "mountain",
    "high_mountain",
    "forest",
    "grassland",
    "desert",
    "snow",
]
ANY_TERRAIN = Literal[
    "deep_ocean",
    "shallow_ocean",
    "plain",
    "hill",
    "mountain",
    "high_mountain",
    "forest",
    "grassland",
    "desert",
    "snow",
    "lake",
]
Region = Literal[
    "north",
    "south",
    "east",
    "west",
    "center",
    "northwest",
    "northeast",
    "southwest",
    "southeast",
    "all",
]

DESTRUCTIVE_TOOLS = {"generate_map"}

TERRAIN_PROFILE = {
    "deep_ocean": (0.15, 0.8),
    "shallow_ocean": (0.34, 0.8),
    "plain": (0.5, 0.5),
    "hill": (0.66, 0.5),
    "mountain": (0.8, 0.4),
    "high_mountain": (0.9, 0.35),
    "forest": (0.55, 0.78),
    "grassland": (0.5, 0.6),
    "desert": (0.45, 0.18),
    "snow": (0.88, 0.5),
    "lake": (0.32, 0.8),
}


class ToolError(Exception):
    """工具参数或执行错误，会作为工具结果回传给模型。"""


class GenerateMapArgs(BaseModel):
    width: int = Field(default=256, ge=64, le=1024)
    height: int = Field(default=256, ge=64, le=1024)
    seed: int = Field(default=202601, ge=0, le=2_147_483_647)
    continent_count: int = Field(default=2, ge=1, le=8)
    ocean_ratio: float = Field(default=0.55, ge=0.2, le=0.85)
    mountain_density: float = Field(default=0.18, ge=0, le=0.6)
    forest_density: float = Field(default=0.35, ge=0, le=1)
    river_count: int = Field(default=4, ge=0, le=20)
    lake_count: int = Field(default=3, ge=0, le=20)
    north_terrain: Optional[LAND_TERRAIN] = None
    south_terrain: Optional[LAND_TERRAIN] = None

    @model_validator(mode="after")
    def check_cells(self):
        if self.width * self.height > MAX_TOTAL_CELLS:
            raise ValueError("地图总格数不得超过 262,144")
        return self


class ModifyTerrainArgs(BaseModel):
    region: Region
    terrain: ANY_TERRAIN
    operation: Literal["replace", "extend"] = "replace"
    source_terrain: Optional[ANY_TERRAIN] = None
    strength: float = Field(default=0.8, ge=0.1, le=1.0)


class AddRiverArgs(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    points: list[list[float]] = Field(min_length=2, max_length=500)


class QueryMapArgs(BaseModel):
    aspect: Literal["overview", "terrain", "features", "layers"] = "overview"


class ValidateMapArgs(BaseModel):
    pass


TOOL_ARG_MODELS = {
    "generate_map": GenerateMapArgs,
    "modify_terrain": ModifyTerrainArgs,
    "add_river": AddRiverArgs,
    "query_map": QueryMapArgs,
    "validate_map": ValidateMapArgs,
}

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "generate_map",
            "description": (
                "重新生成整张地图（破坏性操作，会覆盖当前地形、河流与标记）。"
                "仅在用户明确要求生成新地图或重置地图时使用；"
                "如果只是修改局部地形，必须使用 modify_terrain。"
                "南北狭长时让 width 小于 height；东西狭长时让 width 大于 height。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "width": {"type": "integer", "minimum": 64, "maximum": 1024},
                    "height": {"type": "integer", "minimum": 64, "maximum": 1024},
                    "seed": {"type": "integer", "minimum": 0, "maximum": 2147483647},
                    "continent_count": {"type": "integer", "minimum": 1, "maximum": 8},
                    "ocean_ratio": {"type": "number", "minimum": 0.2, "maximum": 0.85},
                    "mountain_density": {"type": "number", "minimum": 0, "maximum": 0.6},
                    "forest_density": {"type": "number", "minimum": 0, "maximum": 1},
                    "river_count": {"type": "integer", "minimum": 0, "maximum": 20},
                    "lake_count": {"type": "integer", "minimum": 0, "maximum": 20},
                    "north_terrain": {
                        "type": "string",
                        "enum": list(LAND_TERRAIN.__args__),
                        "description": "让地图北半部更偏向该地形，例如 mountain",
                    },
                    "south_terrain": {
                        "type": "string",
                        "enum": list(LAND_TERRAIN.__args__),
                        "description": "让地图南半部更偏向该地形，例如 forest",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "modify_terrain",
            "description": (
                "修改当前地图的局部地形，不重新生成整张地图。"
                "用户说“将北方山脉向西延伸”时，使用 operation=extend、"
                "region=west 或 northwest、terrain=mountain、source_terrain=mountain。"
                "replace 表示把区域内地表替换为目标地形；extend 表示从已有 source_terrain "
                "向该区域扩张。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "region": {
                        "type": "string",
                        "enum": list(Region.__args__),
                    },
                    "terrain": {
                        "type": "string",
                        "enum": list(ANY_TERRAIN.__args__),
                    },
                    "operation": {
                        "type": "string",
                        "enum": ["replace", "extend"],
                    },
                    "source_terrain": {
                        "type": "string",
                        "enum": list(ANY_TERRAIN.__args__),
                    },
                    "strength": {"type": "number", "minimum": 0.1, "maximum": 1},
                },
                "required": ["region", "terrain"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_river",
            "description": "在地图上添加一条河流线要素，坐标使用地图格坐标 [x, y]，必须位于边界内。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "minLength": 1, "maxLength": 80},
                    "points": {
                        "type": "array",
                        "minItems": 2,
                        "maxItems": 500,
                        "items": {
                            "type": "array",
                            "items": {"type": "number"},
                            "minItems": 2,
                            "maxItems": 2,
                        },
                    },
                },
                "required": ["name", "points"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_map",
            "description": (
                "查询当前地图的真实统计信息，包括尺寸、各地形数量、湖泊数量、"
                "河流与标记数量、图层。回答任何数量问题前必须先调用本工具。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "aspect": {
                        "type": "string",
                        "enum": ["overview", "terrain", "features", "layers"],
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "validate_map",
            "description": "校验当前地图文档是否符合 WorldForge 数据约束，返回是否合法与错误列表。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]


@dataclass
class ToolOutcome:
    document: dict
    summary: str
    result: dict = field(default_factory=dict)
    changed: bool = False


def is_destructive(name: str) -> bool:
    return name in DESTRUCTIVE_TOOLS


def summarize_map(document: dict) -> dict:
    width = int(document["width"])
    height = int(document["height"])
    cells = document["cells"]
    counts = Counter(cell["terrain"] for cell in cells)

    lake_cells = {
        index for index, cell in enumerate(cells) if cell.get("terrain") == "lake"
    }
    lake_regions = 0
    while lake_cells:
        lake_regions += 1
        stack = [lake_cells.pop()]
        while stack:
            index = stack.pop()
            x = index % width
            y = index // width
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx = x + dx
                ny = y + dy
                if 0 <= nx < width and 0 <= ny < height:
                    neighbor = ny * width + nx
                    if neighbor in lake_cells:
                        lake_cells.remove(neighbor)
                        stack.append(neighbor)

    features = document.get("features", [])
    feature_counts = Counter(feature.get("type") for feature in features)
    return {
        "width": width,
        "height": height,
        "total_cells": len(cells),
        "name": document.get("name"),
        "seed": document.get("generation", {}).get("seed"),
        "mode": document.get("generation", {}).get("mode"),
        "terrain_counts": dict(counts),
        "lake_cells": counts.get("lake", 0),
        "lake_regions": lake_regions,
        "feature_counts": dict(feature_counts),
        "features": [
            {"name": item.get("name"), "type": item.get("type")}
            for item in features[:20]
        ],
        "layers": [
            {"name": layer.get("name"), "type": layer.get("type"), "visible": layer.get("visible")}
            for layer in document.get("layers", [])
        ],
    }


def _region_match(region: str, x: int, y: int, width: int, height: int) -> bool:
    u = (x + 0.5) / width
    v = (y + 0.5) / height
    north = v < 0.45
    south = v > 0.55
    west = u < 0.45
    east = u > 0.55

    match region:
        case "all":
            return True
        case "center":
            return 0.3 <= u <= 0.7 and 0.3 <= v <= 0.7
        case "north":
            return north
        case "south":
            return south
        case "west":
            return west
        case "east":
            return east
        case "northwest":
            return north and west
        case "northeast":
            return north and east
        case "southwest":
            return south and west
        case "southeast":
            return south and east
    return False


def _set_cell(cell: dict, terrain: str) -> None:
    elevation, moisture = TERRAIN_PROFILE.get(terrain, (0.5, 0.5))
    cell["elevation"] = elevation
    cell["moisture"] = moisture
    cell["terrain"] = terrain


def execute_tool(name: str, arguments: dict, document: dict) -> ToolOutcome:
    """校验并执行一次工具调用。"""
    model = TOOL_ARG_MODELS.get(name)
    if model is None:
        raise ToolError(f"未知工具：{name}")

    try:
        args = model.model_validate(arguments or {})
    except ValidationError as exc:
        raise ToolError(f"工具参数不合法：{exc.errors()[0].get('msg', '校验失败')}") from exc

    if name == "generate_map":
        return _generate_map(args, document)
    if name == "modify_terrain":
        return _modify_terrain(args, document)
    if name == "add_river":
        return _add_river(args, document)
    if name == "query_map":
        stats = summarize_map(document)
        return ToolOutcome(
            document=document,
            summary="已读取地图统计信息",
            result=stats,
            changed=False,
        )
    if name == "validate_map":
        try:
            MapDocument.model_validate(document)
            return ToolOutcome(
                document=document,
                summary="地图数据校验通过",
                result={"valid": True, "errors": []},
                changed=False,
            )
        except ValidationError as exc:
            errors = [
                {"field": ".".join(str(part) for part in item["loc"]), "message": item["msg"]}
                for item in exc.errors()[:20]
            ]
            return ToolOutcome(
                document=document,
                summary=f"地图数据存在 {len(errors)} 个问题",
                result={"valid": False, "errors": errors},
                changed=False,
            )

    raise ToolError(f"工具未实现：{name}")


def _generate_map(args: GenerateMapArgs, document: dict) -> ToolOutcome:
    from app.services.documents import build_generated_document

    parameters = args.model_dump(
        exclude={"width", "height", "seed", "north_terrain", "south_terrain"}
    )
    parameters["north_terrain"] = args.north_terrain
    parameters["south_terrain"] = args.south_terrain
    parameters = {key: value for key, value in parameters.items() if value is not None}

    generated = build_generated_document(
        map_id=document["map_id"],
        name=document.get("name") or "AI 生成地图",
        width=args.width,
        height=args.height,
        seed=args.seed,
        parameters=parameters,
        mode="random",
    )
    generated["style"] = document.get("style", generated["style"])
    stats = summarize_map(generated)
    return ToolOutcome(
        document=generated,
        summary=(
            f"已按种子 {args.seed} 生成 {args.width}×{args.height} 地图"
            f"（海洋比例 {args.ocean_ratio:.2f}，山脉密度 {args.mountain_density:.2f}）"
        ),
        result={"generated": True, **stats},
        changed=True,
    )


def _modify_terrain(args: ModifyTerrainArgs, document: dict) -> ToolOutcome:
    width = int(document["width"])
    height = int(document["height"])
    cells = [dict(cell) for cell in document["cells"]]
    target = args.terrain
    changed = 0

    if args.operation == "extend":
        source = args.source_terrain or target
        radius = max(1, int(round(args.strength * max(4, min(width, height) // 10))))
        frontier = [
            (index % width, index // width)
            for index, cell in enumerate(cells)
            if cell["terrain"] == source
        ]
        for _ in range(radius):
            next_frontier = []
            for x, y in frontier:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx = x + dx
                    ny = y + dy
                    if not (0 <= nx < width and 0 <= ny < height):
                        continue
                    if not _region_match(args.region, nx, ny, width, height):
                        continue
                    cell = cells[ny * width + nx]
                    if cell["terrain"] == target:
                        continue
                    if target not in {"deep_ocean", "shallow_ocean", "lake"} and cell[
                        "terrain"
                    ] in {"deep_ocean", "shallow_ocean", "lake"}:
                        continue
                    _set_cell(cell, target)
                    next_frontier.append((nx, ny))
                    changed += 1
            if not next_frontier:
                break
            frontier = next_frontier
    else:
        for y in range(height):
            for x in range(width):
                if not _region_match(args.region, x, y, width, height):
                    continue
                index = y * width + x
                cell = cells[index]
                if cell["terrain"] == target:
                    continue
                if target not in {"deep_ocean", "shallow_ocean", "lake"} and cell[
                    "terrain"
                ] in {"deep_ocean", "shallow_ocean", "lake"}:
                    continue
                _set_cell(cell, target)
                changed += 1

    updated = {**document, "cells": cells}
    return ToolOutcome(
        document=updated,
        summary=(
            f"已将 {args.region} 区域 {changed} 格地形调整为 {target}"
            f"（{'延伸' if args.operation == 'extend' else '替换'}）"
        ),
        result={"changed_cells": changed, "region": args.region, "terrain": target},
        changed=changed > 0,
    )


def _add_river(args: AddRiverArgs, document: dict) -> ToolOutcome:
    width = int(document["width"])
    height = int(document["height"])
    points = []
    for point in args.points:
        if len(point) != 2:
            raise ToolError("河流坐标必须为 [x, y]")
        x, y = float(point[0]), float(point[1])
        if not (0 <= x < width and 0 <= y < height):
            raise ToolError(f"河流坐标 ({x}, {y}) 超出地图边界")
        points.append([x, y])

    features = list(document.get("features", []))
    feature = {
        "id": f"ai-river-{uuid4().hex[:8]}",
        "type": "river",
        "name": args.name,
        "layer_id": "layer-water",
        "geometry": {"type": "LineString", "coordinates": points},
        "properties": {"source": "ai", "point_count": len(points)},
    }
    features.append(feature)

    return ToolOutcome(
        document={**document, "features": features},
        summary=f"已添加河流「{args.name}」，共 {len(points)} 个坐标点",
        result={"feature_id": feature["id"], "name": args.name, "points": len(points)},
        changed=True,
    )
