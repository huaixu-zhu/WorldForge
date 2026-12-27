"""MapDocument 构造：空白地图与生成地图。

正式随机生成算法尚未实现，这里复用编辑器阶段的演示生成器，
保证返回结构合法、种子可复现；参数会实际影响地形分布。
"""

import json

from app.algorithms.demo_terrain import build_demo_map_document, build_parameterized_map_document


def build_generated_document(
    *,
    map_id: str,
    name: str,
    width: int,
    height: int,
    seed: int,
    parameters: dict,
    mode: str = "random",
) -> dict:
    if mode == "blank":
        base = build_demo_map_document(width, height, seed, "blank")
    elif parameters:
        base = build_parameterized_map_document(
            width,
            height,
            seed,
            "random",
            json.dumps(parameters, ensure_ascii=False, sort_keys=True),
        )
    else:
        base = build_demo_map_document(width, height, seed, "random")

    generation = {
        "mode": mode,
        "seed": None if mode == "blank" else seed,
        "generator_version": None if mode == "blank" else "demo-1.0",
        "parameters": {} if mode == "blank" else parameters,
    }

    return {
        **base,
        "map_id": map_id,
        "name": name,
        "generation": generation,
        "layers": [dict(layer) for layer in base["layers"]],
        "features": base["features"],
    }


def build_blank_document(map_id: str, name: str, width: int, height: int) -> dict:
    return build_generated_document(
        map_id=map_id,
        name=name,
        width=width,
        height=height,
        seed=0,
        parameters={},
        mode="blank",
    )
