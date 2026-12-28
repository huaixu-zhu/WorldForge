"""自定义矢量区域（面要素）的保存、校验、检查与导出。"""

import copy
import json

from fastapi.testclient import TestClient

from app.services.map_check import check_map


def create_project(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/projects",
        json={"name": "矢量区域", "description": "自定义面要素", "width": 64, "height": 64},
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def get_document(client: TestClient, project: dict) -> dict:
    response = client.get(f"/api/v1/maps/{project['map_id']}")
    assert response.status_code == 200, response.text
    return response.json()["data"]["map_data"]


def region_feature() -> dict:
    return {
        "id": "vector-test-1",
        "type": "region",
        "name": "测试区域",
        "layer_id": "layer-custom",
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [[10.0, 10.0], [30.0, 10.0], [30.0, 24.0], [10.0, 24.0], [10.0, 10.0]]
            ],
        },
        "properties": {
            "kind": "矩形",
            "fill": "solid",
            "color": "#E8C87A",
            "note": "测试备注",
        },
    }


def test_default_document_has_custom_layer(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    layer_ids = {layer["id"] for layer in document["layers"]}
    assert "layer-custom" in layer_ids


def test_polygon_feature_roundtrip(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    document["features"] = [region_feature()]

    saved = client.put(f"/api/v1/maps/{project['map_id']}", json={"map_data": document})
    assert saved.status_code == 200, saved.text

    loaded = get_document(client, project)
    feature = loaded["features"][0]
    assert feature["geometry"]["type"] == "Polygon"
    assert feature["geometry"]["coordinates"][0][0] == [10.0, 10.0]
    assert feature["properties"]["note"] == "测试备注"


def test_polygon_requires_closed_ring(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)

    unclosed = copy.deepcopy(region_feature())
    unclosed["geometry"]["coordinates"] = [
        [[10.0, 10.0], [30.0, 10.0], [30.0, 24.0], [10.0, 24.0]]
    ]
    document["features"] = [unclosed]
    rejected = client.put(f"/api/v1/maps/{project['map_id']}", json={"map_data": document})
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "VALIDATION_ERROR"

    outside = copy.deepcopy(region_feature())
    outside["geometry"]["coordinates"] = [
        [[10.0, 10.0], [90.0, 10.0], [90.0, 24.0], [10.0, 24.0], [10.0, 10.0]]
    ]
    document["features"] = [outside]
    rejected = client.put(f"/api/v1/maps/{project['map_id']}", json={"map_data": document})
    assert rejected.status_code == 422


def test_polygon_passes_rule_check(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    document["features"] = [region_feature()]
    result = check_map(document)
    assert result["issues"] == []
    assert result["summary"]["error"] == 0


def test_polygon_export_geojson_and_svg(client: TestClient):
    project = create_project(client)
    document = get_document(client, project)
    document["features"] = [region_feature()]

    geojson = client.post(
        f"/api/v1/maps/{project['map_id']}/export/geojson",
        json={"map_data": document},
    )
    assert geojson.status_code == 200, geojson.text
    collection = json.loads(geojson.text)
    assert collection["features"][0]["geometry"]["type"] == "Polygon"
    assert collection["features"][0]["properties"]["note"] == "测试备注"

    svg = client.post(
        f"/api/v1/maps/{project['map_id']}/export/svg",
        json={"map_data": document},
    )
    assert svg.status_code == 200, svg.text
    assert 'id="custom"' in svg.text
    assert "<polygon" in svg.text
    assert "测试区域" in svg.text
