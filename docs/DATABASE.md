# WorldForge 数据库与地图数据设计文档（DATABASE）

- 文档版本：1.0
- 对应产品版本：V1.0
- 数据库：SQLite
- 数据模型基线：项目元信息 + 地图文档 JSON

---

## 1. 设计目标

1. 保存项目元信息和地图内容。
2. 地图内容必须结构化、可编辑、可校验、可导出。
3. 地图数据与 PixiJS 渲染对象完全分离。
4. 数据结构保持简单，适合初学者实现。
5. 为未来图层、AI、规则检查和版本管理预留扩展空间，但不提前创建无实际用途的复杂表。

## 2. 数据库范围

核心表：

- `projects`：保存项目名称、简介和时间信息。
- `maps`：保存地图尺寸、生成参数和紧凑地图数据。
- `ai_operations`：第七阶段新增，保存 AI 工具调用记录，便于排查问题。

不建立 `users`、`map_versions` 表；当前版本不实现登录、多用户与版本历史。

## 3. 实体关系

```text
projects
   1
   │
   │ project_id
   │
   1
 maps
   │
   │ map_id
   │
   N
ai_operations
```

每个项目在 V1.0 中只有一张主地图。`maps.project_id` 唯一且关联 `projects.id`；AI 操作记录通过 `map_id` / `project_id` 关联，并随项目删除级联清理。

## 4. 数据库表结构

### 4.1 projects

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | TEXT | PRIMARY KEY | UUID 字符串 |
| name | TEXT | NOT NULL | 项目名称，1–80 字符 |
| description | TEXT | NULL | 项目简介，最多 500 字符 |
| created_at | TEXT | NOT NULL | ISO 8601 UTC 时间 |
| updated_at | TEXT | NOT NULL | ISO 8601 UTC 时间 |

建议索引：
- `idx_projects_updated_at`：按更新时间倒序查询。

### 4.2 maps

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | TEXT | PRIMARY KEY | UUID 字符串 |
| project_id | TEXT | NOT NULL, UNIQUE, FK | 所属项目 |
| width | INTEGER | NOT NULL | 地图宽度（格） |
| height | INTEGER | NOT NULL | 地图高度（格） |
| seed | INTEGER | NULL | 最近一次生成使用的种子 |
| generator_version | TEXT | NULL | 生成算法版本 |
| map_data | TEXT | NOT NULL | 紧凑 MapDocument JSON 字符串（见 7.1） |
| created_at | TEXT | NOT NULL | ISO 8601 UTC 时间 |
| updated_at | TEXT | NOT NULL | ISO 8601 UTC 时间 |

约束：
- `width`、`height` 必须为正整数并符合 API 尺寸限制。
- `project_id` 唯一，保证一个项目一张主地图。
- 外键开启 `ON DELETE CASCADE`，或在服务层事务中先删除地图再删除项目。
- `map_data` 必须是合法 JSON，应用层还必须通过 Pydantic 模型校验。

### 4.3 ai_operations

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | TEXT | PRIMARY KEY | UUID 字符串 |
| project_id | TEXT | NOT NULL, FK | 所属项目，级联删除 |
| map_id | TEXT | NOT NULL, FK | 所属地图，级联删除 |
| message | TEXT | NULL | 触发本次操作的用户消息 |
| tool_name | TEXT | NOT NULL | 地图工具名称 |
| arguments | TEXT | NOT NULL | 校验后的工具参数 JSON |
| result_summary | TEXT | NULL | 执行结果摘要 |
| status | TEXT | NOT NULL | `success` / `failed` |
| created_at | TEXT | NOT NULL | ISO 8601 UTC 时间 |

建议索引：`idx_ai_operations_map(map_id, created_at)`。

### 4.4 SQLite 建表参考

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX idx_projects_updated_at
ON projects(updated_at);

CREATE TABLE maps (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL UNIQUE,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    seed INTEGER,
    generator_version TEXT,
    map_data TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
    CHECK(width > 0),
    CHECK(height > 0)
);

CREATE TABLE ai_operations (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    map_id TEXT NOT NULL,
    message TEXT,
    tool_name TEXT NOT NULL,
    arguments TEXT NOT NULL,
    result_summary TEXT,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY(map_id) REFERENCES maps(id) ON DELETE CASCADE
);

CREATE INDEX idx_ai_operations_map
ON ai_operations(map_id, created_at);
```

注意：SQLite 的外键约束需要在每个数据库连接上启用。不要只在建表时执行一次就认为永久生效。

---

## 5. 核心地图文档 MapDocument

`maps.map_data` 保存地图文档。第七阶段起使用紧凑栅格编码（见 7.1），API 请求和响应仍使用完整 `MapDocument` 结构。

### 5.1 顶层结构

```json
{
  "schema_version": "1.0",
  "map_id": "map-uuid",
  "name": "新世界",
  "width": 4,
  "height": 3,
  "coordinate_system": {
    "type": "grid",
    "origin": "top_left",
    "x_direction": "right",
    "y_direction": "down",
    "cell_order": "row_major"
  },
  "generation": {
    "mode": "random",
    "seed": 202601,
    "generator_version": "1.0",
    "parameters": {
      "continent_count": 2,
      "ocean_ratio": 0.55,
      "mountain_density": 0.18,
      "forest_density": 0.35,
      "river_count": 4,
      "lake_count": 3
    },
    "source": {
      "provider": "tianditu",
      "bbox": [120.0, 30.0, 120.05, 30.05],
      "zoom": 15,
      "basemap": "img",
      "attribution": "© 天地图 卫星影像",
      "imported_at": "2026-12-28T02:00:00Z"
    }
  },
  "cells": [
    {"elevation": 0.12, "moisture": 0.60, "terrain": "water_ocean_deep"},
    {"elevation": 0.20, "moisture": 0.58, "terrain": "water_ocean_shelf"},
    {"elevation": 0.52, "moisture": 0.71, "terrain": "land_flat_dry_farmland"},
    {"elevation": 0.48, "moisture": 0.80, "terrain": "land_forest_broadleaf"},
    {"elevation": 0.10, "moisture": 0.55, "terrain": "water_ocean_deep"},
    {"elevation": 0.25, "moisture": 0.60, "terrain": "water_ocean_shelf"},
    {"elevation": 0.63, "moisture": 0.50, "terrain": "land_hill_low"},
    {"elevation": 0.78, "moisture": 0.42, "terrain": "land_mountain_mid"},
    {"elevation": 0.08, "moisture": 0.52, "terrain": "water_ocean_deep"},
    {"elevation": 0.44, "moisture": 0.48, "terrain": "land_flat_dry_farmland"},
    {"elevation": 0.90, "moisture": 0.30, "terrain": "land_mountain_high"},
    {"elevation": 0.35, "moisture": 0.22, "terrain": "land_desert_sandy"}
  ],
  "layers": [
    {
      "id": "layer-terrain",
      "name": "地物栅格",
      "type": "terrain",
      "visible": true,
      "locked": false,
      "opacity": 1.0,
      "sort_order": 0
    },
    {
      "id": "layer-water",
      "name": "水文",
      "type": "water",
      "visible": true,
      "locked": false,
      "opacity": 1.0,
      "sort_order": 1
    },
    {
      "id": "layer-annotation",
      "name": "标注",
      "type": "annotation",
      "visible": true,
      "locked": false,
      "opacity": 1.0,
      "sort_order": 3
    }
  ],
  "features": [],
  "style": {
    "name": "fantasy",
    "version": "1.0"
  }
}
```

以上是结构示例。实际地图 `cells` 数量必须严格等于 `width * height`。示例中的 `map_id`、图层 ID 在实际创建时使用唯一 ID。

### 5.2 字段定义

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| schema_version | string | 是 | 地图数据结构版本 |
| map_id | string | 是 | 地图 UUID |
| name | string | 是 | 地图名称 |
| width | integer | 是 | 地图宽度（格） |
| height | integer | 是 | 地图高度（格） |
| coordinate_system | object | 是 | 坐标约定 |
| generation | object | 是 | 生成方式、种子、算法版本和参数 |
| cells | array | 是 | 行优先栅格数组 |
| layers | array | 是 | 图层配置 |
| features | array | 是 | 独立地图要素 |
| style | object | 是 | 渲染风格配置 |
| terrain_visibility | object | 否 | 三级地物显隐，键为一级/二级分组 ID 或三级代码，缺省表示全部可见 |

### 5.3 栅格 Cell

```json
{
  "elevation": 0.52,
  "moisture": 0.71,
  "terrain": "land_flat_dry_farmland"
}
```

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| elevation | number | 0–1 | 归一化高度值 |
| moisture | number | 0–1 | 归一化湿度值 |
| terrain | string | 三级地物枚举 | 严格对应产品给定的三级分类表 |

`terrain` 使用三级地物代码，一级 3 类、二级 17 类、三级 60 类，完整目录见
`backend/app/core/terrain.py` 与 `frontend/src/constants/terrain.js`：

- 1 水域：`water_ocean_*`（深海/中上层/大陆架/潮间带）、`water_inland_*`（淡水湖/咸水湖/河流/水库）、`water_wetland_*`（淡水沼泽/泥炭/盐沼）
- 2 陆地自然与半自然地表：`land_flat_*`、`land_hill_*`、`land_mountain_*`、`land_forest_*`、`land_desert_*`、`land_cold_*`、`land_wetland_*`
- 3 人工地表：`urban_rural_*`、`urban_residential_*`、`urban_commercial_*`、`urban_industrial_*`、`urban_transport_*`、`urban_public_*`、`urban_green_*`

每个三级地物的显示颜色固定取自分类表给定的 RGB，不随项目变化。

**栅格索引规则：**

`index = y * width + x`

例如，宽度为 4，坐标 `(2, 1)` 的索引为 `1 * 4 + 2 = 6`。

### 5.4 Generation

```json
{
  "mode": "random",
  "seed": 202601,
  "generator_version": "1.0",
  "parameters": {
    "continent_count": 2,
    "ocean_ratio": 0.55,
    "mountain_density": 0.18,
    "forest_density": 0.35,
    "river_count": 4,
    "lake_count": 3
  }
}
```

`mode` 支持：
- `random`：程序生成。
- `blank`：空白底图。
- `imported`：从外部底图导入，当前用于天地图区域。

`source` 为可选对象，记录外部来源。天地图导入时保存 `provider`、经纬度 `bbox`、瓦片 `zoom`、底图类型 `basemap`、署名和导入时间；没有外部来源时可以省略。

```json
{
  "provider": "tianditu",
  "bbox": [120.0, 30.0, 120.05, 30.05],
  "zoom": 15,
  "basemap": "img",
  "attribution": "© 天地图 卫星影像",
  "imported_at": "2026-12-28T02:00:00Z"
}
```

### 5.5 Layer

| 字段 | 类型 | 说明 |
|---|---|---|
| id | string | 唯一图层 ID |
| name | string | 图层名称 |
| type | string | `terrain` / `water` / `annotation` / `custom`（`ecology` 仅为旧结构兼容保留，不再生成） |
| visible | boolean | 是否显示 |
| locked | boolean | 是否锁定编辑 |
| opacity | number | 0–1 透明度 |
| sort_order | integer | 显示顺序 |

默认预置三个图层：`layer-terrain`（地物栅格）、`layer-water`（水文与河流要素）、`layer-annotation`（标注与标记）。
三级地物的显隐由 `terrain_visibility` 控制，不再使用单独的生态图层。

### 5.6 Feature

首版主要为河流等具有路径的地图要素预留结构。

```json
{
  "id": "feature-river-001",
  "type": "river",
  "name": "青河",
  "layer_id": "layer-water",
  "geometry": {
    "type": "LineString",
    "coordinates": [[10, 12], [11, 13], [12, 14]]
  },
  "properties": {
    "river_order": 1,
    "flow_direction": "start_to_end"
  }
}
```

坐标数组中的每个点均为 `[x, y]` 地图格坐标，不是经纬度。首版支持类型至少预留 `river`、`marker`、`region`；实际编辑功能按 PRD 和 ROADMAP 实施。未实现的类型不得在 UI 中显示为可用工具。

### 5.7 Style

```json
{
  "name": "fantasy",
  "version": "1.0"
}
```

风格只影响渲染，不改变 `cells` 和 `features` 的地理数据。V1.0 可先实现一种基础风格；策略游戏风格可作为后续增强。

---

## 6. 地图数据校验规则

后端在创建、生成、保存和导出时必须校验：

1. `schema_version` 必须是支持的版本。
2. `width`、`height` 为合法整数，且 `len(cells) == width * height`。
3. `elevation` 和 `moisture` 均为 0–1 的有限数值，不能为 NaN 或 Infinity。
4. `terrain` 必须属于三级地物目录（60 个代码）。
5. `layers` 中 ID 不重复，透明度在 0–1。
6. 每个 feature 的 `layer_id` 必须引用存在的图层。
7. feature 坐标必须位于地图边界内。
8. `features` 中 ID 不重复。
9. `terrain_visibility` 的键必须是已知的一级/二级分组 ID 或三级代码。
10. 地图尺寸和总格数不得超过 API 约定上限。
11. 所有必需字段缺失时拒绝保存，不得静默补成错误数据。

---

## 7. 数据保存策略

### 7.1 保存方式

V1.0 将地图拆分为「基础参数 + 紧凑栅格 + 结构化矢量要素」保存：

- 项目名称、简介保存在 `projects`。
- 地图宽高、seed、generator_version 保存在 `maps` 独立列。
- 栅格 `cells` 不逐格保存为 JSON 对象，而是按通道编码后存入 `maps.map_data`。
- `layers`、`features`、`style`、`generation` 等结构化信息以 JSON 形式与栅格编码一起保存在 `maps.map_data`。
- API 层始终返回完整 `MapDocument`，前端与接口契约不受存储格式影响。

`maps.map_data` 的存储结构示例（省略结构化字段的具体内容）：

```json
{
  "schema_version": "1.0",
  "storage_version": "compact-1.0",
  "map_id": "map-uuid",
  "name": "北境大陆",
  "width": 512,
  "height": 512,
  "coordinate_system": { "...": "..." },
  "generation": { "...": "..." },
  "layers": [],
  "features": [],
  "style": { "name": "fantasy", "version": "1.0" },
  "raster": {
    "encoding": "zlib+base64",
    "cell_order": "row_major",
    "value_scale": 10000,
    "terrain": "base64(zlib(每格 1 字节地形编码))",
    "elevation": "base64(zlib(每格 2 字节小端整数))",
    "moisture": "base64(zlib(每格 2 字节小端整数))"
  }
}
```

编码规则：

- `terrain`：每个格子 1 字节，按三级地物目录顺序编码（0–59），编码表随目录固定。
- `elevation` / `moisture`：每个格子 2 字节无符号整数（小端），保存值 = `round(原始值 × 10000)`，读取时除以 10000，精度为 0.0001。
- 三个通道分别使用 zlib 压缩后 base64 编码，避免 500×500 地图产生十几 MB 的逐格 JSON。
- 读取时校验各通道解压后的字节数必须等于 `width * height`（数值通道为 `width * height * 2`），长度不符视为数据损坏。
- 三级地物显隐 `terrain_visibility` 与 `layers`、`features` 一样以结构化 JSON 保存，不进入栅格通道。

效果：512×512 地图的完整 `MapDocument` JSON 约 16 MB，紧凑存储通常低于 1 MB；同时保持栅格与矢量要素分离，河流、标记等要素仍以结构化数组保存，便于后续按要素修改。


### 7.2 保存事务

更新地图时：
1. 根据 map_id 查询地图。
2. 校验请求中的 MapDocument。
3. 确认项目和地图关系正确。
4. 更新 `map_data`、`width`、`height`、`seed`、`generator_version` 和更新时间。
5. 提交事务。
6. 返回保存后的地图信息。

任一步骤失败均回滚事务。

### 7.3 时间格式

数据库时间统一使用 ISO 8601 UTC 字符串，例如 `2026-12-27T09:00:00Z`。前端按本地时区显示。

---

## 8. 与 API 的对应关系

| API | 读写数据 |
|---|---|
| `POST /api/v1/projects` | 创建 projects 和初始 maps |
| `GET /api/v1/projects` | 查询 projects 与地图摘要 |
| `GET /api/v1/projects/{id}` | 查询项目元信息 |
| `PATCH /api/v1/projects/{id}` | 更新 projects |
| `DELETE /api/v1/projects/{id}` | 删除 projects，级联删除 maps |
| `GET /api/v1/maps/{id}` | 读取 map_data |
| `PUT /api/v1/maps/{id}` | 校验并更新 map_data |
| `POST /api/v1/maps/{id}/generate` | 生成并返回新的 MapDocument；是否覆盖由前端确认后再 PUT |
| `GET /api/v1/maps/{id}/export/json` | 导出已保存的 MapDocument |

PNG 首选前端基于地图文档导出，不额外创建数据库表。

---

## 9. 未来扩展

| 未来需求 | 扩展方向 |
|---|---|
| 多地图项目 | 新增地图列表关系，移除 project_id 唯一约束 |
| 多用户 | 新增 users，并为 projects 增加 owner_id |
| 地图版本 | 新增 map_versions |
| AI 操作历史 | 新增 ai_records |
| 大型地图 | 栅格压缩、分块存储 |
| GIS 数据 | 增加空间参考信息与 GeoJSON 导入导出 |

扩展前必须先评估迁移方案，不得为了“预留”而在 V1.0 创建未使用的表。

---

## 10. 数据库验收标准

- 能够创建项目和对应地图记录。
- 一个项目在 V1.0 中只有一张主地图。
- 地图文档可序列化为合法 JSON 并重新解析。
- `cells` 数量始终等于 `width * height`。
- 保存后读取的数据与保存前一致。
- 删除项目后对应地图数据被删除。
- 非法数据不能覆盖数据库中的有效地图。
- 数据库设计与 `API.md` 中字段和请求体完全一致。
