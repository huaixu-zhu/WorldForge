"""三级地物分类：目录完整性、生成、显隐持久化与导出。"""

import copy

from fastapi.testclient import TestClient

from app.algorithms.demo_terrain import build_demo_map_document
from app.core import terrain
from app.services import map_export, map_storage


def test_catalog_matches_three_level_table():
    assert len(terrain.TERRAIN_GROUPS) == 3
    level2_count = sum(len(group["level2"]) for group in terrain.TERRAIN_GROUPS)
    assert level2_count == 17
    assert len(terrain.TERRAIN_CODES) == 60
    assert len(set(terrain.TERRAIN_CODES)) == 60

    deep = terrain.TERRAIN_ITEMS["water_ocean_deep"]
    assert deep["level1"] == "water"
    assert deep["level2"] == "water.ocean"
    assert deep["rgb"] == (18, 52, 96)
    assert deep["color"] == "#123460"

    # 每个三级地物都有合法的一级与二级归属
    for code in terrain.TERRAIN_CODES:
        item = terrain.TERRAIN_ITEMS[code]
        assert item["level1"] in {"water", "land", "urban"}
        assert item["level2"].startswith(f"{item['level1']}.")
        assert item["color"].startswith("#") and len(item["color"]) == 7


def _cells(document: dict) -> list:
    """生成器返回紧凑栅格，测试统一还原为逐格列表。"""
    return list(map_storage.with_cells(document)["cells"])


def test_generator_emits_three_level_terrains():
    document = build_demo_map_document(96, 96, 202601, "random")
    codes = {cell["terrain"] for cell in _cells(document)}
    assert codes <= set(terrain.TERRAIN_CODES)
    # 一张随机地图应同时出现水域、陆地与人工地表
    assert any(code.startswith("water_") for code in codes)
    assert any(code.startswith("land_") for code in codes)
    assert any(code.startswith("urban_") for code in codes)
    assert len(codes) >= 10


def test_terrain_visibility_roundtrip_and_validation(client: TestClient):
    created = client.post(
        "/api/v1/projects",
        json={"name": "分级显隐", "description": "三级地物显隐", "width": 64, "height": 64},
    ).json()["data"]
    document = client.get(f"/api/v1/maps/{created['map_id']}").json()["data"]["map_data"]

    document["terrain_visibility"] = {
        "water": False,
        "land.forest": False,
        "land_forest_conifer": True,
    }
    saved = client.put(
        f"/api/v1/maps/{created['map_id']}", json={"map_data": document}
    )
    assert saved.status_code == 200, saved.text

    loaded = client.get(f"/api/v1/maps/{created['map_id']}").json()["data"]["map_data"]
    assert loaded["terrain_visibility"] == document["terrain_visibility"]

    invalid = copy.deepcopy(document)
    invalid["terrain_visibility"] = {"not_a_terrain": False}
    rejected = client.put(
        f"/api/v1/maps/{created['map_id']}", json={"map_data": invalid}
    )
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "VALIDATION_ERROR"


def test_svg_export_skips_hidden_terrain_groups():
    document = build_demo_map_document(64, 64, 7, "random")
    forest = next(
        cell["terrain"] for cell in _cells(document) if cell["terrain"].startswith("land_forest_")
    )
    forest_color = terrain.terrain_color(forest)

    visible_svg = map_export.export_svg(document)
    assert forest_color in visible_svg

    hidden = copy.deepcopy(document)
    hidden["terrain_visibility"] = {"land.forest": False}
    hidden_svg = map_export.export_svg(hidden)
    assert forest_color not in hidden_svg


def test_compact_storage_roundtrip_new_terrain_codes():
    document = build_demo_map_document(64, 64, 11, "random")
    original_cells = _cells(document)
    encoded = map_storage.encode_map_document(document)
    decoded = map_storage.decode_map_document(encoded)

    assert len(decoded["cells"]) == len(original_cells)
    for original, restored in zip(original_cells, decoded["cells"]):
        assert restored["terrain"] == original["terrain"]
        assert abs(restored["elevation"] - original["elevation"]) <= 1e-4
