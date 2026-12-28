"""天地图区域导入的离线测试：不访问真实瓦片服务。"""

import base64
import json
from io import BytesIO

from PIL import Image, ImageDraw

from app.schemas.tianditu import BoundingBox
from app.services import tianditu_service
from app.services.map_storage import decode_map_document


def decode_document(payload: dict) -> dict:
    document = decode_map_document(json.dumps(payload))
    document["cells"] = list(document["cells"])
    return document


def sample_image(size: int = 64) -> Image.Image:
    image = Image.new("RGB", (size, size), (90, 140, 70))
    draw = ImageDraw.Draw(image)

    # 左侧海洋
    draw.rectangle((0, 0, size // 4, size), fill=(20, 65, 135))
    # 内部湖泊，四周被陆地包围
    draw.rectangle((size // 2 - 6, size // 2 - 6, size // 2 + 6, size // 2 + 6), fill=(35, 105, 165))
    # 右下沙漠
    draw.rectangle((size // 2, size // 2 + 8, size, size), fill=(190, 155, 95))
    # 右上雪地
    draw.rectangle((size // 2, 0, size, size // 3), fill=(238, 242, 248))
    return image


def test_choose_zoom_respects_tile_limit():
    bbox = BoundingBox(west=70, south=10, east=140, north=55)
    zoom = tianditu_service.choose_zoom(bbox, max_tiles=64)
    x0, y0, x1, y1 = tianditu_service._tile_range(bbox, zoom)
    assert (x1 - x0 + 1) * (y1 - y0 + 1) <= 64
    assert 3 <= zoom <= 18


def test_plan_region_matches_tile_range():
    bbox = BoundingBox(west=120.0, south=30.0, east=120.05, north=30.05)
    plan = tianditu_service.plan_region(bbox, max_tiles=64)
    x0, y0, x1, y1 = tianditu_service._tile_range(bbox, plan["zoom"])
    assert plan["tile_range"] == {"x0": x0, "y0": y0, "x1": x1, "y1": y1}
    assert plan["tile_count"] == (x1 - x0 + 1) * (y1 - y0 + 1)
    assert plan["tile_count"] <= 64
    assert plan["crop"]["right"] > plan["crop"]["left"]
    assert plan["crop"]["bottom"] > plan["crop"]["top"]


def test_classify_image_separates_ocean_lake_and_land():
    cells = tianditu_service.classify_image(sample_image(), "img")
    terrains = {cell["terrain"] for cell in cells}
    assert any(code.startswith("water_ocean_") for code in terrains)
    assert "water_inland_lake_fresh" in terrains
    assert any(code.startswith("land_forest_") for code in terrains)
    assert any(code.startswith("land_desert_") for code in terrains)
    assert len(cells) == 64 * 64
    assert all(0 <= cell["elevation"] <= 1 for cell in cells)
    assert all(0 <= cell["moisture"] <= 1 for cell in cells)


def test_classify_teal_water_not_vegetation():
    """偏青的浅水、浑浊湖泊不能因为接近绿色被判成草地或森林。"""
    size = 48
    image = Image.new("RGB", (size, size), (96, 128, 64))
    draw = ImageDraw.Draw(image)
    draw.rectangle((12, 12, 34, 34), fill=(44, 100, 112))

    cells = tianditu_service.classify_image(image, "img")
    lake_count = sum(1 for cell in cells if cell["terrain"] == "water_inland_lake_fresh")
    assert lake_count >= 400

    # 水体范围外不应被误判为水域
    for y in range(size):
        for x in range(size):
            if 10 <= x <= 36 and 10 <= y <= 36:
                continue
            assert not cells[y * size + x]["terrain"].startswith("water_")


def test_classify_vegetation_only_image_has_no_water():
    image = Image.new("RGB", (32, 32), (90, 140, 70))
    cells = tianditu_service.classify_image(image, "img")
    assert not any(cell["terrain"].startswith("water_") for cell in cells)


def test_classify_thin_waterway_is_preserved():
    """细窄河道不能被形态学清理或噪点过滤抹掉。"""
    size = 40
    image = Image.new("RGB", (size, size), (96, 128, 64))
    draw = ImageDraw.Draw(image)
    draw.line((5, 20, 34, 20), fill=(48, 104, 112), width=2)

    cells = tianditu_service.classify_image(image, "img")
    water_count = sum(1 for cell in cells if cell["terrain"].startswith("water_"))
    assert water_count >= 50


def test_classify_dark_farmland_is_not_water():
    """深色农田容易在低分辨率影像中呈现青绿色，不能直接判成水体。"""
    image = Image.new("RGB", (32, 32), (16, 48, 48))
    cells = tianditu_service.classify_image(image, "img")
    assert not any(cell["terrain"].startswith("water_") for cell in cells)


def test_classify_uses_vector_water_hint():
    """卫星图中难以分辨的深色湖面，可由同范围矢量底图提供准确水系边界。"""
    size = 40
    image = Image.new("RGB", (size, size), (24, 52, 44))
    hint = Image.new("RGB", (size, size), (245, 243, 236))
    ImageDraw.Draw(hint).rectangle((8, 8, 30, 30), fill=(176, 214, 230))

    cells = tianditu_service.classify_image(image, "img", hint)
    water_count = sum(1 for cell in cells if cell["terrain"].startswith("water_"))
    assert water_count >= 400

    for y in range(size):
        for x in range(size):
            if 6 <= x <= 32 and 6 <= y <= 32:
                continue
            assert not cells[y * size + x]["terrain"].startswith("water_")


def test_classify_dark_water_and_vector_water():
    image = Image.new("RGB", (24, 24), (96, 128, 64))
    draw = ImageDraw.Draw(image)
    draw.rectangle((3, 3, 9, 9), fill=(14, 44, 68))
    cells = tianditu_service.classify_image(image, "img")
    assert any(cell["terrain"] == "water_inland_lake_fresh" for cell in cells)

    vector_image = Image.new("RGB", (24, 24), (245, 243, 236))
    vector_draw = ImageDraw.Draw(vector_image)
    vector_draw.rectangle((4, 4, 12, 12), fill=(176, 214, 230))
    vector_cells = tianditu_service.classify_image(vector_image, "vec")
    assert sum(
        1 for cell in vector_cells if cell["terrain"] == "water_inland_lake_fresh"
    ) >= 50


def test_import_region_creates_project(client, monkeypatch):
    async def fake_stitch(basemap, bbox, width, height):
        return sample_image(width), 14

    monkeypatch.setattr(tianditu_service, "TIANDITU_KEY", "test-key")
    monkeypatch.setattr(tianditu_service, "_stitch_region", fake_stitch)

    response = client.post(
        "/api/v1/tianditu/import",
        json={
            "name": "天地图测试区域",
            "width": 64,
            "height": 64,
            "basemap": "img",
            "bbox": {"west": 120.0, "south": 30.0, "east": 120.05, "north": 30.05},
        },
    )
    assert response.status_code == 201, response.text
    project = response.json()["data"]
    assert project["name"] == "天地图测试区域"
    assert project["width"] == 64 and project["height"] == 64

    imported = decode_document(
        client.get(f"/api/v1/maps/{project['map_id']}").json()["data"]["map_data"]
    )
    assert imported["generation"]["mode"] == "imported"
    assert imported["generation"]["source"]["provider"] == "tianditu"
    assert imported["generation"]["source"]["basemap"] == "img"
    assert len(imported["cells"]) == 64 * 64
    assert imported["coordinate_system"]["cell_order"] == "row_major"


def test_import_region_accepts_browser_image(client, monkeypatch):
    """线上由浏览器直连天地图，后端只解析上传的拼接图。"""
    monkeypatch.setattr(tianditu_service, "TIANDITU_KEY", "")

    buffer = BytesIO()
    sample_image(64).save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")

    response = client.post(
        "/api/v1/tianditu/import",
        json={
            "name": "浏览器拼接导入",
            "width": 64,
            "height": 64,
            "basemap": "img",
            "bbox": {"west": 120.0, "south": 30.0, "east": 120.05, "north": 30.05},
            "image": f"data:image/png;base64,{encoded}",
            "zoom": 15,
        },
    )
    assert response.status_code == 201, response.text
    project = response.json()["data"]
    imported = decode_document(
        client.get(f"/api/v1/maps/{project['map_id']}").json()["data"]["map_data"]
    )
    assert imported["generation"]["mode"] == "imported"
    assert imported["generation"]["source"]["zoom"] == 15
    assert len(imported["cells"]) == 64 * 64
    assert "water_inland_lake_fresh" in {cell["terrain"] for cell in imported["cells"]}


def test_import_region_rejects_bad_image(client, monkeypatch):
    monkeypatch.setattr(tianditu_service, "TIANDITU_KEY", "")
    response = client.post(
        "/api/v1/tianditu/import",
        json={
            "width": 64,
            "height": 64,
            "basemap": "img",
            "bbox": {"west": 120.0, "south": 30.0, "east": 120.05, "north": 30.05},
            "image": "data:image/png;base64,bm90LWFuLWltYWdl",
        },
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_IMAGE"


def test_import_region_rejects_bad_bbox(client, monkeypatch):
    monkeypatch.setattr(tianditu_service, "TIANDITU_KEY", "test-key")
    response = client.post(
        "/api/v1/tianditu/import",
        json={
            "width": 64,
            "height": 64,
            "basemap": "img",
            "bbox": {"west": 121.0, "south": 30.0, "east": 120.0, "north": 31.0},
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_tianditu_status_reports_key_for_browser(client, monkeypatch):
    monkeypatch.setattr(tianditu_service, "TIANDITU_KEY", "test-key")
    body = client.get("/api/v1/tianditu/status").json()["data"]
    assert body["configured"] is True
    # 浏览器端 Key 本身用于前端直连，需要下发给页面；域名白名单负责防滥用
    assert body["browser_key"] == "test-key"
    assert {item["value"] for item in body["basemaps"]} == {"img", "vec", "ter"}


def test_tianditu_status_hides_empty_key(client, monkeypatch):
    monkeypatch.setattr(tianditu_service, "TIANDITU_KEY", "")
    body = client.get("/api/v1/tianditu/status").json()["data"]
    assert body["configured"] is False
    assert body["browser_key"] == ""
