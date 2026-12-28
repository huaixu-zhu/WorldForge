"""三级地物分类目录。

严格对应产品给定的分类表：一级 3 类、二级 17 类、三级 60 类。
三级代码是 MapDocument.cells[].terrain 的枚举取值，颜色为分类表给定的 RGB。
"""

from typing import Any

DEFAULT_TERRAIN = "land_flat_dry_farmland"

# 结构：一级 -> 二级 -> 三级条目
# 三级条目：(代码, 名称, R, G, B, 典型海拔, 典型湿度)
TERRAIN_GROUPS: list[dict[str, Any]] = [
    {
        "id": "water",
        "label": "水域",
        "level2": [
            {
                "id": "water.ocean",
                "label": "海洋水域",
                "items": [
                    ("water_ocean_deep", "深海（>200 m）", 18, 52, 96, 0.12, 0.95),
                    ("water_ocean_mid", "大洋中上层（50–200 m）", 28, 74, 128, 0.18, 0.95),
                    ("water_ocean_shelf", "近海/大陆架（<50 m）", 46, 104, 156, 0.24, 0.92),
                    ("water_ocean_tidal", "潮间带/滨海湿地水域", 104, 168, 176, 0.29, 0.9),
                ],
            },
            {
                "id": "water.inland",
                "label": "内陆地表水域",
                "items": [
                    ("water_inland_lake_fresh", "淡水湖泊（常年）", 64, 140, 198, 0.3, 0.9),
                    ("water_inland_lake_saline", "咸水湖/内陆盐湖", 108, 160, 180, 0.32, 0.8),
                    ("water_inland_river", "河流/运河", 72, 132, 184, 0.3, 0.9),
                    ("water_inland_reservoir", "水库/人工水面", 84, 148, 172, 0.31, 0.9),
                ],
            },
            {
                "id": "water.wetland",
                "label": "内陆湿地水域",
                "items": [
                    ("water_wetland_fresh_marsh", "淡水沼泽", 88, 152, 128, 0.32, 0.95),
                    ("water_wetland_peat", "泥炭地/泥炭沼泽", 76, 116, 96, 0.33, 0.95),
                    ("water_wetland_salt_marsh", "盐沼/碱滩", 136, 168, 152, 0.31, 0.8),
                ],
            },
        ],
    },
    {
        "id": "land",
        "label": "陆地自然与半自然地表",
        "level2": [
            {
                "id": "land.flat",
                "label": "低地与平坦地表",
                "items": [
                    ("land_flat_dry_farmland", "平原（耕地，旱作）", 228, 216, 168, 0.45, 0.45),
                    ("land_flat_paddy", "平原（水田/灌溉农业）", 184, 208, 144, 0.4, 0.72),
                    ("land_flat_steppe", "草原（温带/高寒草甸）", 172, 196, 116, 0.46, 0.38),
                    ("land_flat_meadow", "草甸/湿草甸", 156, 188, 124, 0.44, 0.62),
                ],
            },
            {
                "id": "land.hill",
                "label": "丘陵与台地",
                "items": [
                    ("land_hill_low", "低丘（相对高度 <100 m）", 136, 172, 100, 0.58, 0.5),
                    ("land_hill_high", "高丘/台地（100–200 m）", 120, 152, 88, 0.64, 0.46),
                    ("land_hill_shrub", "灌丛/灌木地", 148, 156, 100, 0.6, 0.34),
                ],
            },
            {
                "id": "land.mountain",
                "label": "山地与高山",
                "items": [
                    ("land_mountain_low", "低山（500–1000 m）", 100, 132, 80, 0.74, 0.5),
                    ("land_mountain_mid", "中山（1000–3500 m）", 84, 108, 72, 0.82, 0.45),
                    ("land_mountain_high", "高山（>3500 m）", 128, 124, 104, 0.9, 0.35),
                    ("land_mountain_bare_rock", "极高山裸岩", 144, 136, 120, 0.96, 0.25),
                ],
            },
            {
                "id": "land.forest",
                "label": "森林",
                "items": [
                    ("land_forest_broadleaf", "阔叶林", 72, 124, 68, 0.55, 0.8),
                    ("land_forest_conifer", "针叶林", 56, 96, 64, 0.68, 0.7),
                    ("land_forest_mixed", "混交林", 64, 108, 68, 0.62, 0.76),
                    ("land_forest_open", "疏林/林地", 104, 136, 84, 0.52, 0.6),
                ],
            },
            {
                "id": "land.desert",
                "label": "荒漠与裸露地表",
                "items": [
                    ("land_desert_sandy", "沙质荒漠/沙地", 212, 188, 132, 0.4, 0.1),
                    ("land_desert_gravel", "砾质荒漠/戈壁", 176, 164, 140, 0.45, 0.12),
                    ("land_desert_rocky", "岩质荒漠/裸岩", 152, 144, 132, 0.55, 0.1),
                    ("land_desert_saline", "盐碱地/盐壳", 196, 200, 188, 0.35, 0.2),
                ],
            },
            {
                "id": "land.cold",
                "label": "冰雪与寒冻地表",
                "items": [
                    ("land_cold_glacier", "冰川", 216, 228, 236, 0.95, 0.3),
                    ("land_cold_snow", "永久积雪", 236, 240, 244, 0.92, 0.35),
                    ("land_cold_tundra", "苔原/冻土地表", 168, 172, 152, 0.7, 0.4),
                ],
            },
            {
                "id": "land.wetland",
                "label": "湿地（陆地过渡型）",
                "items": [
                    ("land_wetland_fresh_marsh", "内陆淡水沼泽", 88, 140, 112, 0.36, 0.92),
                    ("land_wetland_peat", "泥炭沼泽", 76, 104, 88, 0.38, 0.9),
                    ("land_wetland_mangrove", "红树林/潮滩湿地", 72, 116, 100, 0.3, 0.9),
                ],
            },
        ],
    },
    {
        "id": "urban",
        "label": "人工地表（人类居住与利用）",
        "level2": [
            {
                "id": "urban.rural",
                "label": "乡村与低密度居住",
                "items": [
                    ("urban_rural_homestead", "农村宅基地/散居", 244, 220, 168, 0.46, 0.5),
                    ("urban_rural_low_density", "低密度居住区（独立住宅）", 236, 204, 148, 0.48, 0.5),
                    ("urban_rural_mixed", "乡村混合用地（居住+农杂）", 224, 196, 156, 0.47, 0.5),
                ],
            },
            {
                "id": "urban.residential",
                "label": "城镇居住",
                "items": [
                    ("urban_residential_mid", "中密度居住区", 232, 176, 100, 0.5, 0.45),
                    ("urban_residential_high", "高密度居住区（多层/高层）", 216, 140, 72, 0.52, 0.42),
                    ("urban_residential_general", "城镇住宅用地（综合）", 255, 255, 45, 0.5, 0.45),
                ],
            },
            {
                "id": "urban.commercial",
                "label": "商业与服务业",
                "items": [
                    ("urban_commercial_general", "一般商业区", 232, 80, 80, 0.5, 0.4),
                    ("urban_commercial_cbd", "中心商务区（CBD）/高强度商业", 188, 48, 80, 0.52, 0.38),
                    ("urban_commercial_retail", "零售/市场用地", 244, 112, 104, 0.5, 0.42),
                ],
            },
            {
                "id": "urban.industrial",
                "label": "工业与仓储",
                "items": [
                    ("urban_industrial_general", "一般工业区", 156, 124, 168, 0.5, 0.35),
                    ("urban_industrial_heavy", "重工业/大型厂区", 128, 96, 144, 0.5, 0.32),
                    ("urban_industrial_warehouse", "仓储/物流用地", 176, 156, 184, 0.49, 0.36),
                    ("urban_industrial_mining", "采矿/采石场", 148, 132, 124, 0.55, 0.3),
                ],
            },
            {
                "id": "urban.transport",
                "label": "交通与基础设施",
                "items": [
                    ("urban_transport_road", "公路/道路用地", 168, 168, 168, 0.5, 0.4),
                    ("urban_transport_rail", "铁路用地", 136, 136, 144, 0.5, 0.4),
                    ("urban_transport_airport_port", "机场/港口", 184, 184, 192, 0.48, 0.5),
                    ("urban_transport_utility", "公用设施用地（能源/水处理）", 152, 152, 164, 0.5, 0.4),
                ],
            },
            {
                "id": "urban.public",
                "label": "公共管理与公共服务",
                "items": [
                    ("urban_public_education", "教育/科研用地", 232, 132, 176, 0.5, 0.5),
                    ("urban_public_medical", "医疗/社会福利", 244, 152, 136, 0.5, 0.5),
                    ("urban_public_government", "行政/机关团体", 200, 100, 172, 0.5, 0.48),
                    ("urban_public_culture_sports", "文化/体育", 80, 176, 144, 0.5, 0.5),
                ],
            },
            {
                "id": "urban.green",
                "label": "人工开敞绿地",
                "items": [
                    ("urban_green_park", "城市公园/绿地", 144, 196, 120, 0.48, 0.62),
                    ("urban_green_sports", "体育/休闲设施绿地", 120, 172, 104, 0.48, 0.55),
                    ("urban_green_memorial", "墓地/纪念性绿地", 132, 160, 112, 0.48, 0.55),
                ],
            },
        ],
    },
]


def _to_hex(r: int, g: int, b: int) -> str:
    return f"#{r:02X}{g:02X}{b:02X}"


def _build() -> tuple[list[str], dict[str, dict[str, Any]]]:
    codes: list[str] = []
    items: dict[str, dict[str, Any]] = {}
    for level1 in TERRAIN_GROUPS:
        for level2 in level1["level2"]:
            for code, label, r, g, b, elevation, moisture in level2["items"]:
                codes.append(code)
                items[code] = {
                    "code": code,
                    "label": label,
                    "level1": level1["id"],
                    "level1_label": level1["label"],
                    "level2": level2["id"],
                    "level2_label": level2["label"],
                    "rgb": (r, g, b),
                    "color": _to_hex(r, g, b),
                    "elevation": elevation,
                    "moisture": moisture,
                }
    return codes, items


TERRAIN_CODES, TERRAIN_ITEMS = _build()

# 显隐控制可用的键：一级、二级分组 ID 与三级代码
VISIBILITY_KEYS = {
    level1["id"] for level1 in TERRAIN_GROUPS
} | {
    level2["id"] for level1 in TERRAIN_GROUPS for level2 in level1["level2"]
} | set(TERRAIN_CODES)

_WATER_PREFIX = "water_"
_OCEAN_CODES = {code for code in TERRAIN_CODES if code.startswith("water_ocean_")}
_LAKE_CODES = {
    "water_inland_lake_fresh",
    "water_inland_lake_saline",
    "water_inland_reservoir",
}
_MOUNTAIN_CODES = {"land_mountain_high", "land_mountain_bare_rock"}
_FOREST_CODES = {code for code in TERRAIN_CODES if code.startswith("land_forest_")}
_URBAN_CODES = {code for code in TERRAIN_CODES if code.startswith("urban_")}

WATER_TERRAINS = {code for code in TERRAIN_CODES if code.startswith(_WATER_PREFIX)}
OCEAN_TERRAINS = _OCEAN_CODES
LAKE_TERRAINS = _LAKE_CODES
MOUNTAIN_TERRAINS = _MOUNTAIN_CODES
FOREST_TERRAINS = _FOREST_CODES
URBAN_TERRAINS = _URBAN_CODES
LAND_TERRAINS = {
    code for code in TERRAIN_CODES if code.startswith("land_")
} | URBAN_TERRAINS


def terrain_color(code: str, fallback: str = "#4B5568") -> str:
    entry = TERRAIN_ITEMS.get(code)
    return entry["color"] if entry else fallback


def terrain_label(code: str) -> str:
    entry = TERRAIN_ITEMS.get(code)
    return entry["label"] if entry else "未知地物"


def terrain_profile(code: str) -> tuple[float, float]:
    """返回该地物的典型 (elevation, moisture)，供 AI 局部改地形使用。"""
    entry = TERRAIN_ITEMS.get(code)
    if not entry:
        return (0.5, 0.5)
    return (float(entry["elevation"]), float(entry["moisture"]))


def is_water(code: str) -> bool:
    return code in WATER_TERRAINS


def group_is_water(group_id: str) -> bool:
    return group_id == "water"


def catalog() -> dict[str, Any]:
    """返回前端渲染画笔与图层树所需的完整目录。"""
    return {
        "groups": [
            {
                "id": level1["id"],
                "label": level1["label"],
                "children": [
                    {
                        "id": level2["id"],
                        "label": level2["label"],
                        "children": [
                            {
                                "code": code,
                                "label": item["label"],
                                "color": item["color"],
                                "rgb": list(item["rgb"]),
                            }
                            for code, item in TERRAIN_ITEMS.items()
                            if item["level2"] == level2["id"]
                        ],
                    }
                    for level2 in level1["level2"]
                ],
            }
            for level1 in TERRAIN_GROUPS
        ],
        "default": DEFAULT_TERRAIN,
    }
