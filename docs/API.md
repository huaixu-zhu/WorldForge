# WorldForge API 接口设计文档（API）

- 文档版本：1.0
- API 版本前缀：`/api/v1`
- 后端：FastAPI
- 通信方式：HTTP + JSON
- 数据库：SQLite

---

## 1. 通用约定

### 1.1 Base URL

开发环境建议：
- 前端：`http://localhost:5173`
- 后端：`http://127.0.0.1:8000`
- 前端通过 Vite proxy 将 `/api` 转发到后端。

API 示例均省略域名，使用 `/api/v1` 前缀。

### 1.2 数据格式

- 请求体：`application/json`
- 普通响应：`application/json`
- PNG 导出：`image/png` 或浏览器端 Blob 下载
- JSON 导出：`application/json`，建议设置附件文件名。

### 1.3 ID

项目 ID 和地图 ID 使用 UUID 字符串。由后端生成，不由前端自行拼接。

### 1.4 坐标

地图逻辑坐标以格为单位，左上角为原点，X 向右、Y 向下。栅格索引：`index = y * width + x`。这些坐标不是屏幕像素，也不是经纬度。

### 1.5 统一成功响应

单对象接口示例：

```json
{
  "data": {
    "id": "uuid",
    "name": "新世界"
  }
}
```

列表接口示例：

```json
{
  "data": [],
  "meta": {
    "total": 0
  }
}
```

文件下载接口直接返回文件内容，不包装 `data`。

### 1.6 统一错误响应

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "请求参数不合法",
    "details": [
      {
        "field": "width",
        "message": "地图宽度必须在允许范围内"
      }
    ]
  }
}
```

常见 HTTP 状态码：
- `400`：业务请求不合法。
- `404`：项目或地图不存在。
- `422`：Pydantic 请求校验失败。
- `500`：未预期的服务端错误。

不得将 Python 堆栈或数据库内部信息直接返回给普通用户；详细错误写入服务端日志。

---

## 2. 项目接口

### 2.1 创建项目

`POST /api/v1/projects`

请求：

```json
{
  "name": "北境大陆",
  "description": "用于奇幻世界设定",
  "width": 256,
  "height": 256
}
```

字段：
- `name`：必填，1–80 字符。
- `description`：可选，最多 500 字符。
- `width`：可选，默认 256，整数。
- `height`：可选，默认 256，整数。

响应 `201 Created`：

```json
{
  "data": {
    "id": "project-uuid",
    "name": "北境大陆",
    "description": "用于奇幻世界设定",
    "map_id": "map-uuid",
    "width": 256,
    "height": 256,
    "created_at": "2026-12-27T09:00:00Z",
    "updated_at": "2026-12-27T09:00:00Z"
  }
}
```

行为：
- 后端创建项目记录。
- 同时创建一张空白地图记录。
- 空白地图 `generation.mode` 为 `blank`。
- 返回项目 ID 和地图 ID。

验收：
- 创建成功后项目列表可见。
- 数据库中 projects 和 maps 各有对应记录。
- 非法名称或尺寸不创建任何记录。

### 2.2 获取项目列表

`GET /api/v1/projects`

查询参数：
- `limit`：默认 50，范围 1–100。
- `offset`：默认 0，最小 0。

响应 `200 OK`：

```json
{
  "data": [
    {
      "id": "project-uuid",
      "name": "北境大陆",
      "description": "用于奇幻世界设定",
      "map_id": "map-uuid",
      "width": 256,
      "height": 256,
      "created_at": "2026-12-27T09:00:00Z",
      "updated_at": "2026-12-27T09:00:00Z"
    }
  ],
  "meta": {
    "total": 1,
    "limit": 50,
    "offset": 0
  }
}
```

排序：`updated_at` 倒序。

### 2.3 获取项目详情

`GET /api/v1/projects/{project_id}`

响应：

```json
{
  "data": {
    "id": "project-uuid",
    "name": "北境大陆",
    "description": "用于奇幻世界设定",
    "map_id": "map-uuid",
    "width": 256,
    "height": 256,
    "created_at": "2026-12-27T09:00:00Z",
    "updated_at": "2026-12-27T09:00:00Z"
  }
}
```

不存在返回 `404 PROJECT_NOT_FOUND`。

### 2.4 更新项目

`PATCH /api/v1/projects/{project_id}`

请求：

```json
{
  "name": "北境新大陆",
  "description": "修改后的简介"
}
```

允许只传需要修改的字段。名称仍为 1–80 字符，简介最多 500 字符。

响应返回更新后的项目摘要。不得修改地图数据。

### 2.5 删除项目

`DELETE /api/v1/projects/{project_id}`

成功响应：`204 No Content`。

行为：删除项目及其地图记录。前端必须先二次确认。不存在返回 404。

### 2.6 复制项目

`POST /api/v1/projects/{project_id}/copy`

请求（可选）：

```json
{
  "name": "北境大陆 副本"
}
```

- 不传 `name` 时自动使用「原项目名 副本」。
- 复制项目记录与地图数据，生成新的项目 ID 和地图 ID。
- 副本的地图内容与源项目保存时一致，之后两者独立修改。
- 源项目不存在返回 `404 PROJECT_NOT_FOUND`。

响应 `201 Created`：结构与项目摘要一致。

### 2.7 从 JSON 导入项目

`POST /api/v1/projects/import`

请求：

```json
{
  "name": "导入后的项目",
  "description": "从 JSON 备份恢复",
  "map_data": { "...": "完整的 MapDocument" }
}
```

- `map_data`：必填，必须是合法的 `MapDocument`，来源通常为 `GET /maps/{map_id}/export/json`。
- `name`：可选，覆盖文档内的 `name`；不传时使用 `map_data.name`。
- `description`：可选，默认「从 JSON 备份导入」。

行为：

- 后端重新生成项目 ID 与地图 ID，不会覆盖原项目。
- 保留文档中的尺寸、栅格数据、图层、要素、生成参数与样式。
- 文档非法时返回 `422 VALIDATION_ERROR`，不写入任何记录。

响应 `201 Created`：结构与项目摘要一致。导入后可通过 `map_id` 获取完整地图。

---

## 3. 地图接口

### 3.1 获取地图

`GET /api/v1/maps/{map_id}`

响应：

```json
{
  "data": {
    "id": "map-uuid",
    "project_id": "project-uuid",
    "width": 256,
    "height": 256,
    "seed": 202601,
    "generator_version": "1.0",
    "map_data": {
      "schema_version": "1.0",
      "map_id": "map-uuid",
      "name": "北境大陆",
      "width": 256,
      "height": 256,
      "coordinate_system": {
        "type": "grid",
        "origin": "top_left",
        "x_direction": "right",
        "y_direction": "down",
        "cell_order": "row_major"
      },
      "generation": {
        "mode": "blank",
        "seed": null,
        "generator_version": null,
        "parameters": {}
      },
      "cells": [],
      "layers": [],
      "features": [],
      "style": {
        "name": "fantasy",
        "version": "1.0"
      }
    },
    "updated_at": "2026-12-27T09:00:00Z"
  }
}
```

说明：以上 `cells`、`layers` 为结构展示简写。真实响应中 `layers` 必须包含默认图层；栅格统一以紧凑格式返回（见下方 3.1.1），不再逐格输出 `cells`，否则 1024×1024 地图会有数十 MB。

#### 3.1.1 紧凑栅格传输

`GET /maps/{id}`、`PUT /maps/{id}`、`POST /maps/{id}/generate`、`/tianditu/import` 以及检查、导出、AI 接口中的 `map_data` 统一使用紧凑文档：元信息与 `MapDocument` 一致，`cells` 换成三个压缩通道。

```json
{
  "schema_version": "1.0",
  "map_id": "map-uuid",
  "name": "北境大陆",
  "width": 1024,
  "height": 1024,
  "coordinate_system": { "type": "grid", "origin": "top_left", "x_direction": "right", "y_direction": "down", "cell_order": "row_major" },
  "generation": { "mode": "random", "seed": 202601, "generator_version": "demo-1.0", "parameters": {} },
  "layers": [],
  "features": [],
  "terrain_visibility": {},
  "raster": {
    "encoding": "zlib+base64",
    "cell_order": "row_major",
    "value_scale": 10000,
    "terrain": "<base64>",
    "elevation": "<base64>",
    "moisture": "<base64>"
  }
}
```

- `terrain`：每格 1 字节，按三级地物目录顺序编码。
- `elevation` / `moisture`：每格 2 字节小端，按 `value_scale`（1/10000）量化。
- 三个通道分别 deflate（zlib）压缩后 base64；前端使用 `CompressionStream` / `DecompressionStream` 编解码。
- 完整 `cells` 数组仍被接受（兼容旧的 JSON 备份），但仅建议用于小地图。

### 3.2 保存地图

`PUT /api/v1/maps/{map_id}`

请求：

```json
{
  "map_data": {
    "schema_version": "1.0",
    "map_id": "map-uuid",
    "name": "北境大陆",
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
    "layers": [],
    "features": [],
    "style": {"name": "fantasy", "version": "1.0"},
    "terrain_visibility": {"land.forest": false}
  }
}
```

注意：此处以 4 × 3 地图展示完整 12 格数组。正式请求中数组数量必须等于 `width * height`，并应包含完整的坐标系统、默认图层等字段。

`terrain` 必须是三级地物目录中的代码（一级 3 类 / 二级 17 类 / 三级 60 类），不再接受旧的 11 类地形枚举；完整目录见 `docs/DATABASE.md` 5.3 与 `backend/app/core/terrain.py`。

`terrain_visibility` 可选，键为一级分组（`water` / `land` / `urban`）、二级分组（如 `land.forest`）或三级代码（如 `land_forest_conifer`），值为 `false` 时隐藏；未出现的键表示可见。

响应：

```json
{
  "data": {
    "map_id": "map-uuid",
    "width": 4,
    "height": 3,
    "updated_at": "2026-12-27T09:30:00Z",
    "saved": true
  }
}
```

校验：
- 路径 map_id 必须存在。
- `map_data.map_id` 必须与路径 ID 一致。
- 地图尺寸与数组长度一致。
- 地形类型、数值范围、图层 ID 和要素坐标合法。
- 保存使用事务；失败不得覆盖原数据。
- 保存成功时同步更新 maps 和 projects 的 `updated_at`。

### 3.3 生成地图

`POST /api/v1/maps/{map_id}/generate`

请求：

```json
{
  "width": 256,
  "height": 256,
  "seed": 202601,
  "mode": "random",
  "continent_count": 2,
  "ocean_ratio": 0.55,
  "mountain_density": 0.18,
  "forest_density": 0.35,
  "river_count": 4,
  "lake_count": 3
}
```

参数约束：
- `width`、`height`：64–1024，整数，总格数不得超过 1048576（1024×1024）。
- `seed`：0–2147483647。
- `mode`：可选，`random`（默认）或 `blank`；`blank` 返回指定尺寸的空白候选地图。
- `continent_count`：1–8。
- `ocean_ratio`：0.20–0.85。
- `mountain_density`：0–0.60。
- `forest_density`：0–1。
- `river_count`、`lake_count`：0–20。

响应 `200 OK`：

```json
{
  "data": {
    "map_id": "map-uuid",
    "map_data": {
      "schema_version": "1.0",
      "map_id": "map-uuid",
      "name": "北境大陆",
      "width": 256,
      "height": 256,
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
        "parameters": {}
      },
      "cells": [],
      "layers": [],
      "features": [],
      "style": {"name": "fantasy", "version": "1.0"}
    }
  }
}
```

说明：
- 示例中的大数组仅作结构简写，真实响应必须返回完整地图数据。
- 此接口只生成并返回候选地图，不直接覆盖数据库中的现有地图。
- 前端预览后由用户确认，再调用 `PUT /maps/{map_id}` 保存。
- 同样参数和 seed 必须返回相同地图数据。

### 3.4 JSON 导出

`GET /api/v1/maps/{map_id}/export/json`

响应：
- `Content-Type: application/json`
- `Content-Disposition: attachment; filename="map-name.json"`
- Body：完整 `MapDocument` JSON。

导出的是数据库中最近一次保存的版本。若前端存在未保存编辑，应提示先保存，或明确标记导出的是已保存版本。

### 3.5 天地图状态与瓦片代理

`GET /api/v1/tianditu/status`

返回是否已配置 Key 和可用底图：

```json
{
  "data": {
    "configured": true,
    "provider": "tianditu",
    "browser_key": "浏览器端Key",
    "max_tiles": 64,
    "basemaps": [
      {"value": "img", "label": "卫星影像", "attribution": "© 天地图 卫星影像"},
      {"value": "vec", "label": "矢量地图", "attribution": "© 天地图 矢量地图"},
      {"value": "ter", "label": "地形晕渲", "attribution": "© 天地图 地形晕渲"}
    ]
  }
}
```

- `browser_key`：天地图浏览器端 Key，供前端直连瓦片使用。该类型 Key 本身按网页用途发放，防滥用依赖天地图控制台的域名白名单。
- `max_tiles`：单次导入允许拼接的瓦片上限。

`POST /api/v1/tianditu/plan`

前端自行拉取瓦片时的拼接计划，只做坐标计算，不访问天地图。

请求：

```json
{
  "bbox": {"west": 120.0, "south": 30.0, "east": 120.05, "north": 30.05},
  "max_tiles": 64
}
```

响应 `200 OK`：

```json
{
  "data": {
    "zoom": 15,
    "tile_size": 256,
    "tile_range": {"x0": 27306, "y0": 13514, "x1": 27311, "y1": 13519},
    "crop": {"left": 171, "top": 2, "right": 1336, "bottom": 1348},
    "tile_count": 36
  }
}
```

- `tile_range`：需要拉取的瓦片行列范围（含端点）。
- `crop`：相对拼接画布左上角的像素裁剪框。
- 前端按 `https://t<0-7>.tianditu.gov.cn/{layer}_w/wmts?...&tk=<browser_key>` 拉取瓦片，拼成画布后裁剪并缩放。

`GET /api/v1/tianditu/tiles/{layer}/{z}/{x}/{y}`

- `layer`：`img`、`vec`、`ter`。
- 后端携带 `TIANDITU_KEY` 获取瓦片并返回图片，用于本地开发。
- 非法图层、缩放级别或瓦片坐标返回 400；上游失败返回 502。
- 注意：Render 等境外出口 IP 会被天地图 WAF 拦截（HTTP 418），线上请使用 `/tianditu/plan` + 浏览器直连。

### 3.6 天地图区域导入

`POST /api/v1/tianditu/import`

请求：

```json
{
  "name": "江南水乡",
  "width": 256,
  "height": 256,
  "basemap": "img",
  "bbox": {"west": 120.0, "south": 30.0, "east": 120.05, "north": 30.05},
  "image": "data:image/png;base64,...",
  "zoom": 15
}
```

- `bbox`：WGS84 经纬度，必须满足 `west < east`、`south < north`。
- `width` / `height`：64–1024，总格数不超过 1,048,576。
- `basemap`：`img` 卫星、`vec` 矢量、`ter` 地形晕渲。
- `image`：可选。前端已拼接好的 PNG/JPEG，接受 data URL 或裸 base64，上限 8 MB。提供后后端只做像素分类，不访问天地图。
- `zoom`：可选，记录到 `generation.source.zoom`；不传时后端按 bbox 推算。

行为：

- 未提供 `image` 时，后端在瓦片数量上限内选择最高缩放级别，拼接并降采样到目标尺寸（要求已配置 Key）。
- 根据颜色和明暗近似分类为地形；这不是真实高程数据。
- 创建新项目，`generation.mode = "imported"`，并在 `generation.source` 记录天地图来源、bbox、缩放级别、底图与署名。
- 不保存原始瓦片，只保存转换后的 MapDocument。

响应 `201 Created`：结构与项目摘要一致。图片无法解析返回 `400 INVALID_IMAGE`。

---

## 4. PNG 导出约定

V1.0 推荐由前端 PixiJS 导出地图内容，不强制增加后端 PNG 接口。

前端要求：
1. 仅渲染地图内容，不包含工具栏、属性面板和鼠标指针。
2. 使用当前地图数据与当前地图风格。
3. 通过浏览器下载 Blob。
4. 文件名使用项目名称并清理非法文件名字符。
5. 导出失败时提示用户，不得显示成功状态。

如果未来决定改为后端生成 PNG，再新增 `GET /api/v1/maps/{map_id}/export/png`，并同步更新本文档。

---

## 5. 健康检查接口

`GET /api/v1/health`

响应：

```json
{
  "data": {
    "status": "ok",
    "service": "worldforge-api"
  }
}
```

用于前端检查后端是否可用及开发人员排查服务状态。

---

## 6. Pydantic 模型建议

建议定义以下模型（具体代码名可调整，但字段语义不能随意变化）：

- `ProjectCreate`
- `ProjectUpdate`
- `ProjectSummary`
- `GenerationConfig`
- `CellData`
- `CoordinateSystem`
- `GenerationMetadata`
- `LayerData`
- `FeatureGeometry`
- `MapFeature`
- `MapStyle`
- `MapDocument`
- `MapSaveRequest`
- `ProjectImportRequest`
- `TiandituImportRequest`
- `MapSource`
- `MapGenerateRequest`
- `ApiError`

所有范围、枚举和数组长度校验放在后端模型或服务层完成。不要只在 Vue 表单做校验。

---

## 7. API 与数据库映射

| API | 数据库操作 |
|---|---|
| POST `/projects` | 插入 projects、maps |
| POST `/projects/import` | 校验 MapDocument 后插入新 projects、maps |
| GET `/projects` | 查询 projects + maps 摘要 |
| GET `/projects/{id}` | 查询 projects + maps 摘要 |
| PATCH `/projects/{id}` | 更新 projects |
| POST `/projects/{id}/copy` | 复制 projects 与 maps |
| DELETE `/projects/{id}` | 删除 projects，级联 maps |
| GET `/maps/{id}` | 读取 maps.map_data |
| PUT `/maps/{id}` | 校验并更新 maps.map_data |
| POST `/maps/{id}/generate` | 生成候选 MapDocument，不写数据库 |
| GET `/maps/{id}/export/json` | 读取已保存 map_data 并下载 |
| GET `/tianditu/tiles/{layer}/{z}/{x}/{y}` | 后端代理天地图瓦片 |
| POST `/tianditu/import` | 拼接天地图区域并插入新项目、地图 |
| GET `/health` | 返回服务状态 |

---

## 8. 接口验收测试清单

- 创建项目后可查询到项目和地图 ID。
- 项目列表按更新时间倒序。
- 不存在的项目/地图返回 404。
- 非法地图尺寸返回 422 或约定的业务错误。
- 生成接口不会覆盖数据库中原地图。
- 相同参数和 seed 生成相同结果。
- 保存接口能拒绝错误的 cells 数量。
- 保存后 GET 地图返回相同内容。
- 删除项目后地图也不可访问。
- JSON 导出后重新导入，尺寸、栅格、图层和要素保持一致，且不覆盖源项目。
- 天地图区域导入生成 `mode=imported`，并记录来源 bbox、缩放级别与底图类型；非法 bbox 返回 422。
- JSON 导出是完整合法 JSON。
- 健康检查能够确认 API 服务运行状态。

---

## 9. AI 地图助手接口（第七阶段）

模型使用 DeepSeek OpenAI 兼容接口，API Key 只保存在后端环境变量 `DEEPSEEK_API_KEY` 中，接口不得返回 Key。

### 9.1 状态

`GET /api/v1/ai/status`

```json
{
  "data": {
    "configured": true,
    "provider": "deepseek",
    "model": "deepseek-chat",
    "base_url": "https://api.deepseek.com"
  }
}
```

### 9.2 对话与工具调用

`POST /api/v1/ai/chat`

请求：

```json
{
  "map_id": "map-uuid",
  "message": "将北方山脉向西延伸",
  "map_data": { "schema_version": "1.0", "...": "完整 MapDocument，可选" }
}
```

- `map_data` 可选；传入时以编辑器当前状态为准，避免丢弃未保存修改；不传则读取数据库版本。
- 后端只把地图摘要交给模型，不发送整张栅格。

响应：

```json
{
  "data": {
    "message": "已将北方山脉向西延伸。",
    "map_data": { "schema_version": "1.0", "...": "修改后的完整 MapDocument" },
    "operations": [
      { "name": "modify_terrain", "summary": "已将 west 区域 830 格地形调整为 mountain", "status": "success", "changed": true }
    ],
    "pending_actions": [],
    "requires_confirmation": false,
    "model": "deepseek-chat"
  }
}
```

- 查询操作 `map_data` 为 `null`。
- 非破坏性修改返回新地图，前端应用到画布并标记未保存。
- 破坏性操作返回 `requires_confirmation=true` 与 `pending_actions`，此时不返回地图。

### 9.3 确认执行破坏性操作

`POST /api/v1/ai/execute`

```json
{
  "map_id": "map-uuid",
  "message": "重新生成一张地图",
  "actions": [
    { "name": "generate_map", "arguments": { "width": 256, "height": 512, "seed": 202601 } }
  ],
  "map_data": { "schema_version": "1.0", "...": "当前 MapDocument" }
}
```

只有 `generate_map` 等破坏性工具允许通过该接口执行，其他工具返回 `400 AI_ACTION_NOT_CONFIRMABLE`。

### 9.4 操作记录

`GET /api/v1/maps/{map_id}/ai/operations?limit=20`

返回最近的 AI 工具调用记录（工具名、参数、结果摘要、状态、时间）。

### 9.5 工具约束

- `generate_map`：重新生成整张地图，破坏性，需确认。
- `modify_terrain`：局部替换 / 延伸地形，不重新生成地图。
- `add_river`：添加河流线要素。
- `query_map`：查询尺寸、地形计数、湖泊数量、要素与图层。
- `validate_map`：校验 MapDocument。

工具参数先经 Pydantic 校验；AI 不直接操作数据库，地图修改由后端工具在 MapDocument 上执行。
