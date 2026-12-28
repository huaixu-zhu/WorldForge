"""地图导出：JSON、SVG、GeoJSON。

导出函数只接收 MapDocument 字典，不访问数据库；当前编辑状态由前端提交，
因此导出结果与用户看到的地图一致。
"""

import html
import json
import re
from typing import Any, Optional

from app.core.terrain import TERRAIN_ITEMS, terrain_color
from app.services.map_storage import (
    RasterCells,
    TERRAIN_BY_CODE,
    public_view,
    with_cells,
)

# 颜色严格取自三级地物分类表
TERRAIN_COLORS = {code: terrain_color(code) for code in TERRAIN_ITEMS}
# 按编码顺序排列，便于直接读通道时 O(1) 取色
CODE_COLORS = [TERRAIN_COLORS.get(TERRAIN_BY_CODE[index], "#4B5568") for index in range(len(TERRAIN_BY_CODE))]

LAYER_TERRAIN = "layer-terrain"
LAYER_WATER = "layer-water"
LAYER_ANNOTATION = "layer-annotation"
LAYER_CUSTOM = "layer-custom"

EXPORT_MEDIA_TYPES = {
    "json": "application/json",
    "svg": "image/svg+xml",
    "geojson": "application/geo+json",
}


def _layers(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        layer.get("id"): layer
        for layer in document.get("layers") or []
        if isinstance(layer, dict) and layer.get("id")
    }


def _layer_style(
    layers: dict[str, dict[str, Any]], layer_id: str
) -> tuple[bool, float]:
    layer = layers.get(layer_id)
    if not layer:
        return True, 1.0
    visible = layer.get("visible") is not False
    opacity = layer.get("opacity")
    return visible, float(opacity) if isinstance(opacity, (int, float)) else 1.0


def _feature_visible(
    layers: dict[str, dict[str, Any]], feature: dict[str, Any]
) -> tuple[bool, float]:
    feature_type = feature.get("type")
    if feature_type == "river":
        target = LAYER_WATER
    elif feature_type == "region":
        target = LAYER_CUSTOM
    else:
        target = LAYER_ANNOTATION
    visible, opacity = _layer_style(layers, target)
    layer_id = feature.get("layer_id")
    if layer_id and layer_id in layers:
        feature_layer = layers[layer_id]
        visible = visible and feature_layer.get("visible") is not False
        layer_opacity = feature_layer.get("opacity")
        if isinstance(layer_opacity, (int, float)):
            opacity *= float(layer_opacity)
    return visible, opacity


def export_json(document: dict[str, Any]) -> str:
    """JSON 导出统一使用紧凑栅格，百万格地图也只有几百 KB。"""
    return json.dumps(public_view(document), ensure_ascii=False, indent=2)


def export_geojson(document: dict[str, Any]) -> str:
    layers = _layers(document)
    features: list[dict[str, Any]] = []

    for feature in document.get("features") or []:
        if not isinstance(feature, dict):
            continue
        geometry = feature.get("geometry") or {}
        geometry_type = geometry.get("type")
        coordinates = geometry.get("coordinates")
        if geometry_type not in {"Point", "LineString", "Polygon"} or not coordinates:
            continue

        layer_id = feature.get("layer_id")
        layer = layers.get(layer_id) or {}
        properties = dict(feature.get("properties") or {})
        properties.update(
            {
                "feature_id": feature.get("id"),
                "feature_type": feature.get("type"),
                "name": feature.get("name"),
                "layer_id": layer_id,
                "layer_name": layer.get("name"),
                "layer_visible": layer.get("visible") is not False,
            }
        )
        features.append(
            {
                "type": "Feature",
                "id": feature.get("id"),
                "geometry": {
                    "type": geometry_type,
                    "coordinates": coordinates,
                },
                "properties": properties,
            }
        )

    width = document.get("width") or 0
    height = document.get("height") or 0
    coordinate_system = document.get("coordinate_system") or {}
    collection = {
        "type": "FeatureCollection",
        "name": document.get("name") or "WorldForge Map",
        "bbox": [0, 0, width, height],
        "coordinate_system": coordinate_system,
        "features": features,
    }
    return json.dumps(collection, ensure_ascii=False, indent=2)


def _svg_escape(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def _terrain_hidden(visibility: dict[str, bool], terrain: str) -> bool:
    """三级地物显隐：任一层级被关闭即视为隐藏。"""
    item = TERRAIN_ITEMS.get(terrain)
    if not item:
        return False
    for key in (terrain, item["level2"], item["level1"]):
        if visibility.get(key) is False:
            return True
    return False


def _terrain_color(visibility: dict[str, bool], cell: dict[str, Any]) -> Optional[str]:
    terrain = cell.get("terrain") or "land_flat_dry_farmland"
    if _terrain_hidden(visibility, terrain):
        return None
    return TERRAIN_COLORS.get(terrain, "#4B5568")


def _terrain_runs(width: int, height: int, cells: Any, visibility: dict[str, bool]):
    """按行输出连续同色区间，紧凑栅格直接读通道，避免逐格造字典。"""
    if isinstance(cells, RasterCells):
        codes = cells.codes
        palette = [
            None if _terrain_hidden(visibility, name) else CODE_COLORS[index]
            for index, name in TERRAIN_BY_CODE.items()
        ]
        for y in range(height):
            row_start = y * width
            run_start = 0
            current = palette[codes[row_start]]
            for x in range(1, width + 1):
                color = palette[codes[row_start + x]] if x < width else None
                if color != current:
                    if current:
                        yield y, run_start, x - run_start, current
                    run_start = x
                    current = color
        return

    for y in range(height):
        row_start = y * width
        if row_start >= len(cells):
            return
        run_start = 0
        first_cell = cells[row_start] if isinstance(cells[row_start], dict) else {}
        current = _terrain_color(visibility, first_cell)
        for x in range(1, width + 1):
            color = None
            if x < width:
                index = row_start + x
                cell = cells[index] if index < len(cells) and isinstance(cells[index], dict) else {}
                color = _terrain_color(visibility, cell)
            if color != current:
                if current:
                    yield y, run_start, x - run_start, current
                run_start = x
                current = color


def export_svg(document: dict[str, Any]) -> str:
    document = with_cells(document)
    width = int(document.get("width") or 1)
    height = int(document.get("height") or 1)
    cells = document.get("cells") or []
    layers = _layers(document)
    visibility = document.get("terrain_visibility") or {}

    terrain_visible, terrain_opacity = _layer_style(layers, LAYER_TERRAIN)
    water_visible, water_opacity = _layer_style(layers, LAYER_WATER)
    annotation_visible, annotation_opacity = _layer_style(layers, LAYER_ANNOTATION)
    custom_visible, custom_opacity = _layer_style(layers, LAYER_CUSTOM)

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img">'
        ),
        f"<title>{_svg_escape(document.get('name') or 'WorldForge Map')}</title>",
        (
            "<metadata>"
            f"map_id={_svg_escape(document.get('map_id'))};"
            f"size={width}x{height};"
            f"terrain={_svg_escape((document.get('generation') or {}).get('mode'))}"
            "</metadata>"
        ),
        f'<rect width="{width}" height="{height}" fill="#0b0e13"/>',
    ]

    if terrain_visible:
        parts.append(f'<g id="terrain" opacity="{terrain_opacity:.3f}" shape-rendering="crispEdges">')
        for y, run_start, run_length, color in _terrain_runs(width, height, cells, visibility):
            parts.append(
                f'<rect x="{run_start}" y="{y}" width="{run_length}" height="1" '
                f'fill="{color}"/>'
            )
        parts.append("</g>")

    if water_visible:
        parts.append(
            f'<g id="water" opacity="{water_opacity:.3f}" fill="none" stroke="#9ad4f2" '
            'stroke-linecap="round" stroke-linejoin="round">'
        )
        river_width = max(0.6, min(width, height) / 300)
        for feature in document.get("features") or []:
            if not isinstance(feature, dict) or feature.get("type") != "river":
                continue
            visible, _opacity = _feature_visible(layers, feature)
            if not visible:
                continue
            coordinates = (feature.get("geometry") or {}).get("coordinates") or []
            if len(coordinates) < 2:
                continue
            points = " ".join(
                f"{float(point[0]) + 0.5:.2f},{float(point[1]) + 0.5:.2f}"
                for point in coordinates
                if isinstance(point, list) and len(point) >= 2
            )
            parts.append(
                f'<polyline points="{points}" stroke-width="{river_width:.3f}">'
                f"<title>{_svg_escape(feature.get('name') or feature.get('id'))}</title>"
                "</polyline>"
            )
        parts.append("</g>")

    if custom_visible:
        parts.append(f'<g id="custom" opacity="{custom_opacity:.3f}">')
        for feature in document.get("features") or []:
            if not isinstance(feature, dict) or feature.get("type") != "region":
                continue
            visible, _opacity = _feature_visible(layers, feature)
            if not visible:
                continue
            geometry = feature.get("geometry") or {}
            geometry_type = geometry.get("type")
            coordinates = geometry.get("coordinates") or []
            if geometry_type not in {"Polygon", "LineString"} or not coordinates:
                continue
            properties = feature.get("properties") or {}
            color = str(properties.get("color") or "#e8c87a")
            solid = str(properties.get("fill") or "") == "solid"
            ring = coordinates[0] if geometry_type == "Polygon" else coordinates
            points = " ".join(
                f"{float(point[0]) + 0.5:.2f},{float(point[1]) + 0.5:.2f}"
                for point in ring
                if isinstance(point, list) and len(point) >= 2
            )
            tag = "polygon" if geometry_type == "Polygon" else "polyline"
            fill = color if solid else "none"
            fill_opacity = "0.32" if solid else "0"
            parts.append(
                f'<{tag} points="{points}" fill="{fill}" fill-opacity="{fill_opacity}" '
                f'stroke="{color}" stroke-width="{max(0.8, min(width, height) / 400):.2f}">'
                f"<title>{_svg_escape(feature.get('name') or feature.get('id'))}</title>"
                f"</{tag}>"
            )
        parts.append("</g>")

    if annotation_visible:
        parts.append(f'<g id="annotation" opacity="{annotation_opacity:.3f}">')
        radius = max(2.0, min(width, height) / 90)
        font_size = max(4.0, min(width, height) / 38)
        for feature in document.get("features") or []:
            if not isinstance(feature, dict):
                continue
            if feature.get("type") != "marker":
                continue
            visible, _opacity = _feature_visible(layers, feature)
            if not visible:
                continue
            coordinates = (feature.get("geometry") or {}).get("coordinates") or []
            if not coordinates:
                continue

            point = coordinates[0]
            x = float(point[0]) + 0.5
            y = float(point[1]) + 0.5
            label = feature.get("name") or feature.get("id")
            parts.append(
                f'<g><title>{_svg_escape(label)}</title>'
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius + 1.2:.2f}" fill="#0b0e13" fill-opacity="0.65"/>'
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius:.2f}" fill="#7fe0b5"/>'
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius * 0.42:.2f}" fill="#0d2b24"/>'
                f'<text x="{x + radius + 2:.2f}" y="{y + font_size * 0.35:.2f}" '
                f'font-size="{font_size:.2f}" fill="#e9eef5">{_svg_escape(label)}</text>'
                "</g>"
            )
        parts.append("</g>")

    parts.append(
        f'<rect x="0.5" y="0.5" width="{max(width - 1, 0)}" height="{max(height - 1, 0)}" '
        'fill="none" stroke="#93a7c7" stroke-opacity="0.35"/>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def export_content(
    document: dict[str, Any], export_format: str
) -> tuple[str, str, str]:
    """返回 (内容, MIME 类型, 文件名)。"""
    if export_format == "json":
        return export_json(document), EXPORT_MEDIA_TYPES["json"], export_filename(document, "json")
    if export_format == "geojson":
        return (
            export_geojson(document),
            EXPORT_MEDIA_TYPES["geojson"],
            export_filename(document, "geojson"),
        )
    if export_format == "svg":
        return export_svg(document), EXPORT_MEDIA_TYPES["svg"], export_filename(document, "svg")
    raise ValueError(f"不支持的导出格式：{export_format}")


def export_filename(document: dict[str, Any], extension: str) -> str:
    name = str(document.get("name") or "worldforge-map").strip() or "worldforge-map"
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", name)
    return f"{name}.{extension}"
