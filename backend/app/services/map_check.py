"""地图规则检查。

规则只读取 MapDocument，不修改数据，也不访问数据库。
所有检查都支持通过 disabled_rules 关闭，以兼容魔法、浮空大陆等幻想设定。
"""

from collections import deque
from typing import Any, Callable, Iterable, Optional

from app.services.map_storage import RasterCells, TERRAIN_BY_CODE, TERRAIN_CODES

RULE_DEFINITIONS = [
    {
        "id": "river_continuity",
        "label": "河流路径连续性",
        "description": "相邻河流节点必须位于同一格或八邻接格内，不能出现断裂或重复点。",
    },
    {
        "id": "river_elevation",
        "label": "河流流向与高程",
        "description": "河流应从高处流向低处；明显逆流会判定为错误，轻微抬升判定为警告。",
    },
    {
        "id": "lake_boundary",
        "label": "湖泊边界完整性",
        "description": "检查湖泊是否贴边、面积过小，或与海洋直接连通。",
    },
    {
        "id": "mountain_region",
        "label": "山脉区域检查",
        "description": "检查孤立山峰以及高山直接临海等可能不符合地理预期的区域。",
    },
    {
        "id": "feature_properties",
        "label": "地图要素属性完整性",
        "description": "检查要素名称、图层引用、几何类型、坐标范围、属性与重复 ID。",
    },
]

KNOWN_RULES = {rule["id"] for rule in RULE_DEFINITIONS}

_LAKE_TERRAINS = {
    "water_inland_lake_fresh",
    "water_inland_lake_saline",
    "water_inland_reservoir",
}
_MOUNTAIN_TERRAINS = {"land_mountain_high", "land_mountain_bare_rock"}
_OCEAN_TERRAINS = {
    "water_ocean_deep",
    "water_ocean_mid",
    "water_ocean_shelf",
    "water_ocean_tidal",
}
_RIVER_ELEVATION_WARNING = 0.01
_RIVER_ELEVATION_ERROR = 0.1
_MAX_ISSUES_PER_RULE = 40


def _issue(
    rule: str,
    severity: str,
    message: str,
    feature: Optional[dict[str, Any]] = None,
    location: Optional[list[int]] = None,
) -> dict[str, Any]:
    issue: dict[str, Any] = {
        "rule": rule,
        "severity": severity,
        "message": message,
    }
    if feature:
        issue["feature_id"] = feature.get("id")
        issue["feature_name"] = feature.get("name")
    if location:
        issue["location"] = [int(location[0]), int(location[1])]
    return issue


def _features(document: dict[str, Any]) -> list[dict[str, Any]]:
    features = document.get("features")
    return features if isinstance(features, list) else []


def _cell_at(document: dict[str, Any], x: float, y: float) -> Optional[dict[str, Any]]:
    width = int(document.get("width") or 0)
    height = int(document.get("height") or 0)
    cells = document.get("cells") or []
    if not (0 <= x < width and 0 <= y < height):
        return None
    index = int(y) * width + int(x)
    if index < 0 or index >= len(cells):
        return None
    cell = cells[index]
    return cell if isinstance(cell, dict) else None


def _in_bounds(document: dict[str, Any], x: float, y: float) -> bool:
    width = int(document.get("width") or 0)
    height = int(document.get("height") or 0)
    return 0 <= x < width and 0 <= y < height


def _river_features(document: dict[str, Any]) -> Iterable[dict[str, Any]]:
    for feature in _features(document):
        if isinstance(feature, dict) and feature.get("type") == "river":
            yield feature


def _check_river_continuity(document: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for feature in _river_features(document):
        if len(issues) >= _MAX_ISSUES_PER_RULE:
            break
        coordinates = (feature.get("geometry") or {}).get("coordinates") or []
        if len(coordinates) < 2:
            issues.append(
                _issue(
                    "river_continuity",
                    "error",
                    f"河流「{feature.get('name') or feature.get('id')}」少于两个坐标点。",
                    feature,
                    coordinates[0] if coordinates else None,
                )
            )
            continue

        previous: Optional[list[float]] = None
        for position, point in enumerate(coordinates):
            if not isinstance(point, list) or len(point) < 2:
                issues.append(
                    _issue(
                        "river_continuity",
                        "error",
                        f"河流第 {position + 1} 个坐标格式无效。",
                        feature,
                    )
                )
                continue
            x, y = float(point[0]), float(point[1])
            if not _in_bounds(document, x, y):
                issues.append(
                    _issue(
                        "river_continuity",
                        "error",
                        f"河流第 {position + 1} 个坐标 ({x:g}, {y:g}) 超出地图边界。",
                        feature,
                        [x, y],
                    )
                )

            if previous is not None:
                dx = abs(x - previous[0])
                dy = abs(y - previous[1])
                if dx == 0 and dy == 0:
                    issues.append(
                        _issue(
                            "river_continuity",
                            "warning",
                            f"河流第 {position} 与第 {position + 1} 个坐标重复。",
                            feature,
                            [x, y],
                        )
                    )
                elif max(dx, dy) > 1:
                    issues.append(
                        _issue(
                            "river_continuity",
                            "error",
                            f"河流在第 {position} 段断裂：坐标间隔为 ({dx:g}, {dy:g})。",
                            feature,
                            [x, y],
                        )
                    )
            previous = [x, y]
    return issues


def _check_river_elevation(document: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for feature in _river_features(document):
        if len(issues) >= _MAX_ISSUES_PER_RULE:
            break
        coordinates = (feature.get("geometry") or {}).get("coordinates") or []
        for index in range(1, len(coordinates)):
            start = coordinates[index - 1]
            end = coordinates[index]
            if not (isinstance(start, list) and isinstance(end, list)):
                continue
            if len(start) < 2 or len(end) < 2:
                continue

            start_cell = _cell_at(document, float(start[0]), float(start[1]))
            end_cell = _cell_at(document, float(end[0]), float(end[1]))
            if not start_cell or not end_cell:
                continue

            start_elevation = float(start_cell.get("elevation") or 0)
            end_elevation = float(end_cell.get("elevation") or 0)
            rise = end_elevation - start_elevation
            if rise <= _RIVER_ELEVATION_WARNING:
                continue

            severity = "error" if rise > _RIVER_ELEVATION_ERROR else "warning"
            issues.append(
                _issue(
                    "river_elevation",
                    severity,
                    (
                        f"河流「{feature.get('name') or feature.get('id')}」第 {index} 段逆流："
                        f"高程由 {start_elevation:.3f} 上升到 {end_elevation:.3f}。"
                    ),
                    feature,
                    start,
                )
            )
    return issues


def _terrain_reader(cells: Any) -> Callable[[int], Optional[str]]:
    """按索引读取地物名；紧凑栅格直接读通道，避免逐格造字典。"""
    if isinstance(cells, RasterCells):
        codes = cells.codes
        return lambda index: TERRAIN_BY_CODE.get(codes[index])

    def read(index: int) -> Optional[str]:
        cell = cells[index]
        return cell.get("terrain") if isinstance(cell, dict) else None

    return read


def _collect_components(
    document: dict[str, Any], terrains: set[str]
) -> list[tuple[list[list[int]], bool, bool]]:
    """返回 (格子列表, 是否贴边, 是否邻接海洋)。"""
    width = int(document.get("width") or 0)
    height = int(document.get("height") or 0)
    cells = document.get("cells") or []
    total = len(cells)

    codes = cells.codes if isinstance(cells, RasterCells) else None
    if codes is not None:
        # 紧凑栅格直接比较编码，避免百万次地物名查表
        targets: set[int] | set[str] = {TERRAIN_CODES[name] for name in terrains}
        oceans: set[int] | set[str] = {TERRAIN_CODES[name] for name in _OCEAN_TERRAINS}

        def terrain_of(index: int) -> Any:
            return codes[index]

    else:
        targets = terrains
        oceans = _OCEAN_TERRAINS
        terrain_at = _terrain_reader(cells)

        def terrain_of(index: int) -> Any:
            return terrain_at(index)

    visited: set[int] = set()
    components: list[tuple[list[list[int]], bool, bool]] = []

    for y in range(height):
        for x in range(width):
            index = y * width + x
            if index in visited or index >= total:
                continue
            if terrain_of(index) not in targets:
                continue

            queue: deque[tuple[int, int]] = deque([(x, y)])
            visited.add(index)
            points: list[list[int]] = []
            touches_edge = False
            touches_ocean = False

            while queue:
                current_x, current_y = queue.popleft()
                points.append([current_x, current_y])
                if (
                    current_x == 0
                    or current_y == 0
                    or current_x == width - 1
                    or current_y == height - 1
                ):
                    touches_edge = True

                for offset_x, offset_y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    next_x = current_x + offset_x
                    next_y = current_y + offset_y
                    if not (0 <= next_x < width and 0 <= next_y < height):
                        continue
                    next_index = next_y * width + next_x
                    if next_index >= total:
                        continue
                    next_terrain = terrain_of(next_index)
                    if next_terrain in oceans:
                        touches_ocean = True
                    if next_terrain in targets and next_index not in visited:
                        visited.add(next_index)
                        queue.append((next_x, next_y))

            components.append((points, touches_edge, touches_ocean))
    return components


def _check_lake_boundary(document: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for points, touches_edge, touches_ocean in _collect_components(document, _LAKE_TERRAINS):
        if len(issues) >= _MAX_ISSUES_PER_RULE:
            break
        first = points[0] if points else None
        if len(points) < 3:
            issues.append(
                _issue(
                    "lake_boundary",
                    "warning",
                    f"湖泊区域仅 {len(points)} 格，面积过小，可能只是水洼。",
                    location=first,
                )
            )
        if touches_edge:
            issues.append(
                _issue(
                    "lake_boundary",
                    "warning",
                    "湖泊与地图边界相连，边界可能不完整。",
                    location=first,
                )
            )
        if touches_ocean:
            issues.append(
                _issue(
                    "lake_boundary",
                    "warning",
                    "湖泊与海洋直接相连，可能缺少海岸或堤岸边界。",
                    location=first,
                )
            )
    return issues


def _check_mountain_region(document: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    width = int(document.get("width") or 0)
    height = int(document.get("height") or 0)
    cells = document.get("cells") or []

    for points, _touches_edge, touches_ocean in _collect_components(
        document, _MOUNTAIN_TERRAINS
    ):
        if len(issues) >= _MAX_ISSUES_PER_RULE:
            break
        first = points[0] if points else None
        if len(points) < 3:
            issues.append(
                _issue(
                    "mountain_region",
                    "warning",
                    "存在面积小于 3 格的孤立山峰或微型山脉。",
                    location=first,
                )
            )
        if touches_ocean:
            high_mountain = False
            for point in points:
                cell = _cell_at(document, point[0], point[1])
                if cell and cell.get("terrain") in {
                    "land_mountain_high",
                    "land_mountain_bare_rock",
                }:
                    high_mountain = True
                    break
            if high_mountain:
                issues.append(
                    _issue(
                        "mountain_region",
                        "warning",
                        "高山区域直接邻接海洋，缺少丘陵或海岸过渡。",
                        location=first,
                    )
                )
    return issues


def _flatten_points(geometry_type: Any, coordinates: Any) -> Optional[list[Any]]:
    """把几何坐标展开为点列表；结构非法时返回 None。"""
    if not isinstance(coordinates, list) or not coordinates:
        return None
    if geometry_type == "Polygon":
        points: list[Any] = []
        for ring in coordinates:
            if not isinstance(ring, list) or not ring:
                return None
            points.extend(ring)
        return points
    return coordinates


def _check_feature_properties(document: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    width = int(document.get("width") or 0)
    height = int(document.get("height") or 0)
    layers = document.get("layers") or []
    layer_ids = {
        layer.get("id") for layer in layers if isinstance(layer, dict) and layer.get("id")
    }

    seen_ids: set[str] = set()
    for feature in _features(document):
        if not isinstance(feature, dict):
            issues.append(_issue("feature_properties", "error", "存在格式无效的要素。"))
            continue

        feature_id = feature.get("id")
        name = (feature.get("name") or "").strip()
        feature_type = feature.get("type")
        layer_id = feature.get("layer_id")
        geometry = feature.get("geometry") or {}
        coordinates = geometry.get("coordinates") or []
        properties = feature.get("properties")

        if not feature_id:
            issues.append(_issue("feature_properties", "error", "要素缺少 ID。"))
        elif feature_id in seen_ids:
            issues.append(
                _issue(
                    "feature_properties",
                    "error",
                    f"要素 ID「{feature_id}」重复。",
                    feature,
                )
            )
        else:
            seen_ids.add(feature_id)

        if not name:
            issues.append(
                _issue("feature_properties", "error", "要素名称为空。", feature)
            )
        if layer_id not in layer_ids:
            issues.append(
                _issue(
                    "feature_properties",
                    "error",
                    f"要素引用了不存在的图层「{layer_id}」。",
                    feature,
                )
            )

        expected_geometry = {"marker": "Point", "river": "LineString"}.get(feature_type)
        geometry_type = geometry.get("type")
        if feature_type not in {"river", "marker", "region"}:
            issues.append(
                _issue(
                    "feature_properties",
                    "error",
                    f"要素类型「{feature_type}」不受支持。",
                    feature,
                )
            )
        elif feature_type == "region":
            if geometry_type not in {"Polygon", "LineString"}:
                issues.append(
                    _issue(
                        "feature_properties",
                        "error",
                        "region 要素的几何类型应为 Polygon 或 LineString。",
                        feature,
                    )
                )
        elif geometry_type != expected_geometry:
            issues.append(
                _issue(
                    "feature_properties",
                    "error",
                    f"{feature_type} 要素的几何类型应为 {expected_geometry}。",
                    feature,
                )
            )

        points = _flatten_points(geometry_type, coordinates)
        if not isinstance(coordinates, list) or not coordinates or points is None:
            issues.append(
                _issue("feature_properties", "error", "要素缺少几何坐标或结构无效。", feature)
            )
        else:
            for index, point in enumerate(points):
                if not isinstance(point, list) or len(point) < 2:
                    issues.append(
                        _issue(
                            "feature_properties",
                            "error",
                            f"要素第 {index + 1} 个坐标格式无效。",
                            feature,
                        )
                    )
                    break
                if not _in_bounds(document, float(point[0]), float(point[1])):
                    issues.append(
                        _issue(
                            "feature_properties",
                            "error",
                            f"要素坐标 ({point[0]:g}, {point[1]:g}) 超出 {width}×{height} 地图边界。",
                            feature,
                            [point[0], point[1]],
                        )
                    )
                    break

        if not isinstance(properties, dict):
            issues.append(
                _issue("feature_properties", "error", "要素属性必须是对象。", feature)
            )
        elif not properties:
            issues.append(
                _issue(
                    "feature_properties",
                    "warning",
                    "要素没有任何自定义属性，可能缺少类型、数量等说明。",
                    feature,
                )
            )

        if len(issues) >= _MAX_ISSUES_PER_RULE:
            break
    return issues


_RULE_CHECKS = {
    "river_continuity": _check_river_continuity,
    "river_elevation": _check_river_elevation,
    "lake_boundary": _check_lake_boundary,
    "mountain_region": _check_mountain_region,
    "feature_properties": _check_feature_properties,
}


def check_map(
    document: dict[str, Any], disabled_rules: Optional[Iterable[str]] = None
) -> dict[str, Any]:
    """执行启用的规则，返回问题列表、规则状态与汇总。"""
    disabled = {rule for rule in (disabled_rules or []) if rule in KNOWN_RULES}
    issues: list[dict[str, Any]] = []
    rule_results: list[dict[str, Any]] = []

    for definition in RULE_DEFINITIONS:
        rule_id = definition["id"]
        if rule_id in disabled:
            rule_results.append(
                {
                    **definition,
                    "enabled": False,
                    "status": "disabled",
                    "issue_count": 0,
                }
            )
            continue

        rule_issues = _RULE_CHECKS[rule_id](document)
        issues.extend(rule_issues)
        if any(issue["severity"] == "error" for issue in rule_issues):
            status = "error"
        elif any(issue["severity"] == "warning" for issue in rule_issues):
            status = "warning"
        else:
            status = "normal"

        rule_results.append(
            {
                **definition,
                "enabled": True,
                "status": status,
                "issue_count": len(rule_issues),
            }
        )

    return {
        "issues": issues,
        "rules": rule_results,
        "disabled_rules": sorted(disabled),
        "summary": {
            "error": sum(1 for issue in issues if issue["severity"] == "error"),
            "warning": sum(1 for issue in issues if issue["severity"] == "warning"),
            "normal_rules": sum(1 for rule in rule_results if rule["status"] == "normal"),
        },
    }
