"""第八阶段测试：地图规则检查与 JSON/SVG/GeoJSON 导出。"""

import copy
import json

from fastapi.testclient import TestClient

from app.services.map_check import check_map
from app.services.map_storage import decode_map_document


def create_project(client: TestClient, name: str = "规则测试") -> dict:
    response = client.post(
        "/api/v1/projects",
        json={"name": name, "description": "检查与导出", "width": 64, "height": 64},
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def decode_document(payload: dict) -> dict:
    document = decode_map_document(json.dumps(payload))
    document["cells"] = list(document["cells"])
    return document


def get_document(client: TestClient, project: dict) -> dict:
    response = client.get(f"/api/v1/maps/{project['map_id']}")
    assert response.status_code == 200, response.text
    return decode_document(response.json()["data"]["map_data"])


def run_check(client: TestClient, map_id: str, document: dict, disabled: list[str] | None = None):
    response = client.post(
        f"/api/v1/maps/{map_id}/check",
        json={"map_data": document, "disabled_rules": disabled or []},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def river_feature(coordinates: list[list[int]], properties: dict | None = None) -> dict:
    return {
        "id": "river-1",
        "type": "river",
        "name": "测试河",
        "layer_id": "layer-water",
        "geometry": {"type": "LineString", "coordinates": coordinates},
        "properties": properties if properties is not None else {"length_cells": 2},
    }


def marker_feature() -> dict:
    return {
        "id": "marker-1",
        "type": "marker",
        "name": "测试港",
        "layer_id": "layer-annotation",
        "geometry": {"type": "Point", "coordinates": [[10, 10]]},
        "properties": {"kind": "port"},
    }


def set_terrain(document: dict, x: int, y: int, terrain: str, elevation: float | None = None) -> None:
    cell = document["cells"][y * document["width"] + x]
    cell["terrain"] = terrain
    if elevation is not None:
        cell["elevation"] = elevation


def test_rule_catalog(client: TestClient):
    response = client.get("/api/v1/map-rules")
    assert response.status_code == 200
    rules = response.json()["data"]["rules"]
    ids = {rule["id"] for rule in rules}
    assert ids == {
        "river_continuity",
        "river_elevation",
        "lake_boundary",
        "mountain_region",
        "feature_properties",
    }
    assert all(rule["label"] and rule["description"] for rule in rules)


def test_clean_map_has_no_issues(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    result = run_check(client, project["map_id"], document)
    assert result["issues"] == []
    assert result["summary"] == {"error": 0, "warning": 0, "normal_rules": 5}
    assert all(rule["status"] == "normal" for rule in result["rules"])


def test_river_continuity_and_elevation(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    document["features"] = [river_feature([[1, 1], [2, 1], [3, 1]])]

    ok = run_check(client, project["map_id"], document)
    assert ok["summary"]["error"] == 0

    broken = copy.deepcopy(document)
    broken["features"] = [river_feature([[1, 1], [6, 1]])]
    broken_result = run_check(client, project["map_id"], broken)
    assert broken_result["summary"]["error"] >= 1
    assert any(
        issue["rule"] == "river_continuity" and issue["severity"] == "error"
        for issue in broken_result["issues"]
    )

    uphill = copy.deepcopy(document)
    set_terrain(uphill, 1, 1, "land_flat_dry_farmland", 0.2)
    set_terrain(uphill, 2, 1, "land_mountain_mid", 0.85)
    uphill["features"] = [river_feature([[1, 1], [2, 1]])]
    uphill_result = run_check(client, project["map_id"], uphill)
    assert any(
        issue["rule"] == "river_elevation" and issue["severity"] == "error"
        for issue in uphill_result["issues"]
    )


def test_disabled_rule_is_ignored(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    document["features"] = [river_feature([[1, 1], [8, 8]])]

    result = run_check(
        client, project["map_id"], document, disabled=["river_continuity"]
    )
    status = {rule["id"]: rule["status"] for rule in result["rules"]}
    assert status["river_continuity"] == "disabled"
    assert all(issue["rule"] != "river_continuity" for issue in result["issues"])
    assert result["disabled_rules"] == ["river_continuity"]


def test_lake_boundary_and_mountain_region(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)

    set_terrain(document, 0, 0, "water_inland_lake_fresh")
    set_terrain(document, 1, 0, "water_inland_lake_fresh")
    set_terrain(document, 30, 30, "land_mountain_high")
    result = run_check(client, project["map_id"], document)

    rules = {rule["id"]: rule for rule in result["rules"]}
    assert rules["lake_boundary"]["status"] == "warning"
    assert rules["mountain_region"]["status"] == "warning"
    messages = " ".join(issue["message"] for issue in result["issues"])
    assert "湖泊" in messages and "山峰" in messages


def test_feature_properties_warning_and_raw_errors(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    document["features"] = [marker_feature()]
    document["features"][0]["properties"] = {}

    result = run_check(client, project["map_id"], document)
    assert any(
        issue["rule"] == "feature_properties" and issue["severity"] == "warning"
        for issue in result["issues"]
    )

    raw = copy.deepcopy(document)
    raw["features"][0]["layer_id"] = "missing-layer"
    raw["features"].append(copy.deepcopy(raw["features"][0]))
    raw_result = check_map(raw)
    assert raw_result["summary"]["error"] >= 2
    assert any("不存在的图层" in issue["message"] for issue in raw_result["issues"])


def test_export_json_matches_current_document(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    document["features"] = [river_feature([[1, 1], [2, 1]]), marker_feature()]
    document["layers"][0]["visible"] = False

    response = client.post(
        f"/api/v1/maps/{project['map_id']}/export/json",
        json={"map_data": document},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/json")
    assert "attachment" in response.headers["content-disposition"]
    exported = json.loads(response.text)
    # 导出与保存统一使用紧凑栅格：元信息一致，栅格可无损还原
    assert exported["map_id"] == document["map_id"]
    assert exported["features"] == document["features"]
    assert exported["layers"] == document["layers"]
    restored = decode_document(exported)
    assert len(restored["cells"]) == len(document["cells"])
    assert restored["cells"][0] == document["cells"][0]


def test_export_geojson_is_valid_feature_collection(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    document["features"] = [river_feature([[1, 1], [2, 1]]), marker_feature()]

    response = client.post(
        f"/api/v1/maps/{project['map_id']}/export/geojson",
        json={"map_data": document},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/geo+json")

    collection = json.loads(response.text)
    assert collection["type"] == "FeatureCollection"
    assert collection["bbox"] == [0, 0, 64, 64]
    assert len(collection["features"]) == 2

    river, marker = collection["features"]
    assert river["geometry"]["type"] == "LineString"
    assert river["geometry"]["coordinates"] == [[1, 1], [2, 1]]
    assert river["properties"]["feature_id"] == "river-1"
    assert marker["geometry"]["type"] == "Point"
    assert marker["properties"]["kind"] == "port"


def test_export_svg_contains_terrain_and_features(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    document["features"] = [river_feature([[1, 1], [2, 1]]), marker_feature()]

    response = client.post(
        f"/api/v1/maps/{project['map_id']}/export/svg",
        json={"map_data": document},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("image/svg+xml")
    svg = response.text
    assert svg.startswith("<?xml")
    assert '<svg xmlns="http://www.w3.org/2000/svg"' in svg
    assert 'id="terrain"' in svg
    assert "测试河" in svg and "测试港" in svg
    assert "<polyline" in svg and "<circle" in svg


def test_export_uses_saved_document_when_body_is_empty(client: TestClient):
    project = create_project(client)
    response = client.post(f"/api/v1/maps/{project['map_id']}/export/json")
    assert response.status_code == 200, response.text
    assert json.loads(response.text)["map_id"] == project["map_id"]


def test_export_errors(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)

    invalid = client.post(
        f"/api/v1/maps/{project['map_id']}/export/png",
        json={"map_data": document},
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "EXPORT_FORMAT_UNSUPPORTED"

    mismatch = copy.deepcopy(document)
    mismatch["map_id"] = "another-map"
    response = client.post(
        f"/api/v1/maps/{project['map_id']}/export/json",
        json={"map_data": mismatch},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "MAP_ID_MISMATCH"

    missing = client.post(
        "/api/v1/maps/not-found/export/json",
        json={"map_data": document},
    )
    assert missing.status_code == 404
