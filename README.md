# WorldForge

WorldForge 是面向小说创作者、游戏开发者与桌面游戏创作者的虚拟世界地图生成与编辑平台。
项目当前处于 **V1.0 + AI 地图助手 + 规则检查/导出 + 天地图区域导入** 阶段：编辑器、项目管理、地图持久化、JSON 导入、天地图像素化导入、AI Function Calling 与多格式导出已打通。

![WorldForge 首页](docs/screenshots/home.jpg)
![地图编辑器](docs/screenshots/editor.jpg)
![规则检查](docs/screenshots/rules.jpg)

## 在线演示

- 前端：https://worldforge-1.onrender.com
- 后端健康检查：https://worldforge-8kxc.onrender.com/api/v1/health

> 当前部署在 Render Free 静态站点与 Web Service。实例冷启动可能需要几十秒；SQLite 无持久化磁盘，服务重启后数据会重置。

## 当前进度

| 模块 | 状态 |
|---|---|
| 前端工程（Vue 3 + Vite + Element Plus） | 已完成 |
| 首页 / 项目管理 / 地图创建 / 地图编辑器 | UI 已完成 |
| PixiJS 地图渲染（地形、河流、城市标记） | 已完成 |
| 缩放 / 拖动 / 居中 / 坐标换算 | 已完成 |
| 后端工程（FastAPI + SQLite） | 已完成 |
| 项目 CRUD、复制、级联删除 | 已完成 |
| 地图保存 / 加载 / 候选生成 / JSON 导入导出 | 已完成 |
| 天地图矩形框选、瓦片代理与像素化导入 | 已完成 |
| 紧凑栅格存储与 MapDocument 校验 | 已完成 |
| 三级地物分类（一级 3 / 二级 17 / 三级 60）与逐级显隐 | 已完成 |
| 图层显隐 / 透明度 / 锁定与要素属性保存 | 已完成 |
| AI 地图助手（DeepSeek Function Calling） | 已完成（需配置后端 Key） |
| AI 操作记录与破坏性操作确认 | 已完成 |
| 地图规则检查（河流 / 湖泊 / 山脉 / 要素属性） | 已完成，支持关闭规则 |
| PNG / JSON / SVG / GeoJSON 导出 | 已完成 |
| API 自动化测试（57 项 + 1 项真实 AI 调用） | 已完成 |
| 地形 / 水域 / 植被笔刷编辑、撤销重做 | 未实现（下一阶段） |
| 正式随机地图生成算法 | 未实现（当前为增强演示生成器） |

## 技术栈

| 层次 | 技术 |
|---|---|
| 前端框架 | Vue 3（Composition API，JavaScript） |
| 构建工具 | Vite |
| UI 组件 | Element Plus |
| 路由 | Vue Router |
| 地图渲染 | PixiJS 8（WebGL） |
| 区域选择 | Leaflet 1.9 |
| 后端框架 | Python 3.12 + FastAPI |
| 图像处理 | Pillow（天地图瓦片拼接与像素分类） |
| ASGI 服务器 | Uvicorn |
| 数据库 | SQLite（标准库 `sqlite3`，V1.0 暂不引入 ORM） |

不使用 TypeScript，不引入当前阶段用不到的依赖。

## 目录结构

```text
WorldForge/
├── frontend/
│   ├── src/
│   │   ├── assets/          # 静态资源
│   │   ├── components/      # 通用、项目、编辑器组件
│   │   ├── views/           # 首页 / 项目管理 / 地图创建 / 地图编辑器
│   │   ├── router/          # 路由定义
│   │   ├── stores/          # 项目与编辑器状态（对接后端 API）
│   │   ├── services/        # API 客户端、项目与地图接口
│   │   ├── constants/       # 地形、生成参数、工具定义
│   │   ├── styles/          # 设计变量与全局样式
│   │   └── utils/           # 格式化等工具
│   ├── vite.config.js       # 开发服务器与 /api 代理
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/             # 路由层：健康检查、项目、地图
│   │   ├── core/            # 配置、SQLite 连接、统一错误处理
│   │   ├── models/          # 预留数据模型目录
│   │   ├── schemas/         # 项目与 MapDocument Pydantic 模型
│   │   ├── services/        # 项目 / 地图业务逻辑、紧凑栅格编解码
│   │   ├── algorithms/      # 演示地图生成器
│   │   └── main.py          # FastAPI 应用入口
│   ├── data/                # 运行时生成的 SQLite 数据库
│   ├── tests/               # API 与数据一致性测试
│   ├── requirements.txt
│   ├── requirements-dev.txt # pytest / httpx
│   └── .venv/               # 本地虚拟环境（不提交）
├── docs/                    # PRD / TECH / DATABASE / API / ROADMAP
├── .gitignore
└── README.md
```

## 环境要求

- Node.js ≥ 18（当前开发环境为 Node 24）
- Python ≥ 3.10

> 环境说明：本机 `python` 命令指向 Python 3.6.4，无法运行 FastAPI。
> `py` 启动器提供 Python 3.12.5，因此创建虚拟环境与安装依赖统一使用 `py -3.12`。

## 后端启动

```powershell
cd backend

# 首次运行：创建虚拟环境（仓库中已创建，可跳过）
py -3.12 -m venv .venv

# 安装依赖
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 启动开发服务器
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- API 根地址：http://127.0.0.1:8000/api/v1
- 健康检查：http://127.0.0.1:8000/api/v1/health
- 接口文档：http://127.0.0.1:8000/docs
- 首次启动会自动在 `backend/data/worldforge.db` 创建 `projects` 与 `maps` 表

> PowerShell 若禁止执行 `Activate.ps1`，无需激活虚拟环境，直接使用 `.\.venv\Scripts\python.exe` 即可。

## 前端启动

```powershell
cd frontend
npm install
npm run dev
```

访问 http://localhost:5173 。

## 前后端通信

- 开发环境由 Vite 代理转发：`/api` → `http://127.0.0.1:8000`（见 `frontend/vite.config.js`）。
- 前端统一请求前缀为 `/api/v1`，封装在 `frontend/src/services/api.js`，自动解包 `{ "data": ... }` 响应并处理统一错误结构。
- 连通性验证：启动前后端后访问 http://localhost:5173/api/v1/health ，应返回：

```json
{ "data": { "status": "ok", "service": "worldforge-api" } }
```

### 项目与地图持久化接口

前端已全部改为调用以下真实接口（详见 `docs/API.md`）：

```text
POST   /api/v1/projects               创建项目，同时创建空白地图
POST   /api/v1/projects/import        从完整 MapDocument JSON 导入新项目
GET    /api/v1/projects               项目列表（按更新时间倒序）
GET    /api/v1/projects/{id}          项目详情
PATCH  /api/v1/projects/{id}          修改名称 / 简介
DELETE /api/v1/projects/{id}          删除项目并级联删除地图
POST   /api/v1/projects/{id}/copy     复制项目与地图数据
GET    /api/v1/maps/{id}              读取完整 MapDocument
PUT    /api/v1/maps/{id}              校验并保存完整 MapDocument
POST   /api/v1/maps/{id}/generate     生成候选地图（不写库）
POST   /api/v1/maps/{id}/check        对当前或已保存地图执行规则检查
POST   /api/v1/maps/{id}/export/json  导出当前编辑状态 JSON
POST   /api/v1/maps/{id}/export/svg   导出当前编辑状态 SVG
POST   /api/v1/maps/{id}/export/geojson 导出当前编辑状态 GeoJSON
GET    /api/v1/map-rules              规则目录（前端据此生成开关）
GET    /api/v1/maps/{id}/export/json  导出最近一次保存的版本
GET    /api/v1/tianditu/status        天地图配置状态
GET    /api/v1/tianditu/tiles/{layer}/{z}/{x}/{y}  后端代理天地图瓦片
POST   /api/v1/tianditu/import        框选区域像素化并创建项目
```

- 创建项目时 `POST /projects` 会自动写入 `projects` 与 `maps` 两条记录，空白地图 `generation.mode = "blank"`。
- 地图编辑后点击保存或按 `Ctrl/Cmd + S`，前端调用 `PUT /maps/{id}`；保存失败会在工具栏与状态栏提示，不会显示成功。
- 生成接口只返回候选 MapDocument；用户确认后前端立即调用 `PUT /maps/{id}` 落库，因此重新打开项目可恢复。
- 进入编辑器时先读取项目摘要，再通过 `GET /maps/{id}` 获取地图并恢复尺寸、seed、生成参数、图层与要素。
- 后端保存前会校验 `schema_version`、栅格数量、数值范围、地形枚举、图层引用、要素坐标与 ID 唯一性；失败整体回滚，不覆盖旧数据。
- 项目页「导入 JSON」可读取导出的 MapDocument，确认尺寸、图层和要素数量后创建新项目；后端重新生成项目与地图 ID，不覆盖原项目。
- JSON 是唯一可完整恢复项目的格式；PNG/SVG 只是画面，GeoJSON 只包含空间要素，不能恢复栅格地形。

### 数据保存与加载流程

1. **创建项目**：`POST /projects` 在一个事务中写入项目与空白地图；前端跳转到创建页。
2. **生成候选地图**：创建页调用 `POST /maps/{id}/generate`，后端按尺寸与 seed 生成候选 MapDocument，不修改数据库。
3. **确认并保存**：用户点击生成后，前端调用 `PUT /maps/{id}` 保存候选地图；数据库同时更新 `maps` 与 `projects.updated_at`。
4. **编辑状态**：编辑器把 MapDocument 作为唯一数据源，图层显隐、透明度、要素名称与属性修改会标记为「未保存」。
5. **保存**：前端补齐 `map_id`、尺寸、generation、layers、features 后提交；后端 Pydantic 校验通过后编码为紧凑格式写入 `maps.map_data`，事务提交后才返回成功。
6. **重新打开**：`GET /maps/{id}` 读取紧凑数据，还原为完整 MapDocument 返回；编辑器据此恢复地形、图层、要素与生成参数，实现「关闭页面再打开」一致。
7. **复制 / 删除**：复制会解码源地图、替换新 `map_id` 与名称后重新编码写入；删除项目依赖外键级联删除地图。
8. **失败处理**：校验失败返回 `422 VALIDATION_ERROR`，资源不存在返回 `404`，服务端异常返回 `500 INTERNAL_ERROR`；错误结构统一为 `{ "error": { "code", "message", "details" } }`。

### 紧凑栅格存储

完整 MapDocument 直接存 JSON 会使 512×512 地图达到约 16 MB。实际 `maps.map_data` 使用：

- `terrain`：每格 1 字节枚举编码；
- `elevation` / `moisture`：每格 2 字节，按 `1/10000` 量化；
- 三个通道分别 zlib 压缩后 base64；
- `layers`、`features`、`generation`、`style` 仍以结构化 JSON 保存，栅格与矢量要素分离。

读取时还原为与 API 完全一致的 MapDocument，接口契约不变。

### 三级地物分类与图层显隐

地图栅格的 `terrain` 严格采用产品给定的三级分类表，不再是早期的 11 类地形：

| 级别 | 数量 | 示例 |
|---|---|---|
| 一级 | 3 | 水域、陆地自然与半自然地表、人工地表 |
| 二级 | 17 | 海洋水域、内陆地表水域、森林、荒漠与裸露地表、城镇居住、交通与基础设施…… |
| 三级 | 60 | 深海（>200 m）、淡水湖泊、阔叶林、沙质荒漠、高密度居住区、机场/港口…… |

- 完整目录与颜色定义在 `backend/app/core/terrain.py` 与 `frontend/src/constants/terrain.js`，两端保持一致。
- 每个三级地物的显示颜色固定为分类表给定的 RGB，渲染时叠加高度阴影，不改变数据。
- 编辑器「图层」页签是一棵三级地物树：一级、二级分组可整体勾选或取消，三级地物可单独切换；取消一级/二级会同时影响其下所有三级地物。
- 显隐状态保存在 `MapDocument.terrain_visibility`，随项目一起保存；只影响绘制与导出，不修改栅格数据。
- 左侧「地物画笔」按一级切换、二级分组、三级色块选择当前地物。
- 旧版 11 类地形枚举不再兼容：旧的已保存项目需要重新生成或重新导入 JSON。

### 地图规则检查

编辑器右侧「检查」页签会对当前未保存状态执行后端规则：

| 规则 | 检查内容 |
|---|---|
| 河流路径连续性 | 坐标间隔超过 1 格、重复点、越界、少于两个点 |
| 河流流向与高程 | 相邻节点高程上升；轻微抬升为警告，明显逆流为错误 |
| 湖泊边界完整性 | 湖泊贴边、面积小于 3 格、与海洋直接连通 |
| 山脉区域检查 | 小于 3 格的孤立山峰、高山直接临海 |
| 要素属性完整性 | 名称、图层引用、几何类型、坐标范围、属性对象、重复 ID |

结果分为 `error`、`warning`、`normal`，前端展示汇总与逐条问题。每条规则都可关闭，关闭状态保存在浏览器本地，以兼容魔法河流、浮空大陆等设定；检查只读，不修改地图。

### 地图导出

| 格式 | 实现 | 说明 |
|---|---|---|
| PNG | 前端 Canvas | 按完整地图范围重绘地形、森林、河流与标记，遵循图层显隐和透明度，不包含工具栏和鼠标高亮 |
| JSON | 后端 | 完整 MapDocument，包含当前未保存的图层与要素修改 |
| SVG | 后端 | 地形按行游程绘制为矩形，河流为 polyline、标记为 circle/text，可缩放 |
| GeoJSON | 后端 | RFC 7946 FeatureCollection，包含 Point/LineString、自定义属性、bbox 与地图坐标系 |

- 前端导出时提交当前 `MapDocument` 快照，因此导出内容与画布一致，不要求先保存。
- 导出失败（格式不支持、地图不存在、地图 ID 不一致、网络错误）会通过工具栏消息明确提示。
- PNG 在浏览器端编码，其余格式由后端返回 `Content-Disposition` 文件名。

### 地图导入

- 项目页点击「导入 JSON」，选择由 JSON 导出得到的 MapDocument 文件。
- 前端先检查文件大小（不超过 64 MB）和基本结构，再展示确认框；后端执行完整校验。
- 导入会创建新的项目与地图记录，保留尺寸、栅格数据、生成参数、图层、要素和样式。
- 非法 JSON、字段缺失、栅格数量不符、图层引用错误或坐标越界都会返回明确错误，不会写入数据库。
- 导入完成后自动进入编辑器；原项目与源地图不受影响。

### 天地图区域导入

- 项目页点击「天地图导入」，在 Leaflet 地图上拖拽矩形选择区域。
- 可选卫星影像、矢量地图、地形晕渲，输出 128/256/512 像素。
- 瓦片获取有两条路径：
  - 本地开发：浏览器请求后端 `/tianditu/tiles`，由后端携带 Key 拉取瓦片。
  - 线上部署：Render 等境外出口 IP 会被天地图 WAF 拦截（HTTP 418），因此浏览器按 `POST /tianditu/plan` 返回的拼接计划直接用浏览器端 Key 拉取瓦片，拼接降采样后把 PNG 交给 `/tianditu/import` 分类。
- 后端在瓦片数量上限内选择最高缩放级别，拼接后降采样并分类为地形。
- 导入结果是 `generation.mode = "imported"`，`generation.source` 保存 bbox、缩放级别、底图类型与「© 天地图」署名。
- 天地图不提供真实高程，`elevation` 与地形是对影像颜色的近似解释；导入后可继续用编辑器或 AI 修改。
- 需要浏览器端 Key，并在天地图控制台把线上前端域名加入白名单。浏览器端 Key 本身按天地图设计用于网页，因此 `/tianditu/status` 会把它下发给前端；防滥用依赖域名白名单。

配置：

```env
TIANDITU_KEY=你的浏览器端Key
TIANDITU_REFERER=https://worldforge-1.onrender.com
TIANDITU_MAX_TILES=64
```

`TIANDITU_REFERER` 只影响后端代理路径；本机若需要走后端代理，白名单需包含 `localhost`，或把该值改成 `http://localhost:5173`。

### 后端测试

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests -q
```

测试使用独立的临时 SQLite 数据库，覆盖项目 CRUD、复制、级联删除、地图保存/加载一致性、JSON 导出后再导入的完整还原、非法导入拒绝、紧凑存储体积、生成确定性、进程重启后恢复，以及规则检查、规则关闭、JSON/SVG/GeoJSON 导出、天地图瓦片选择与像素分类。

## AI 地图助手（DeepSeek）

### 配置模型 Key

1. 在 https://platform.deepseek.com/api_keys 创建 API Key。
2. 将 `backend/.env.example` 复制为 `backend/.env`，填入真实 Key：

```env
DEEPSEEK_API_KEY=sk-你的Key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_TIMEOUT=60
```

3. 重启后端。`backend/.env` 已被 `.gitignore` 忽略，不会提交；Key 只在后端使用，前端只能通过 `/api/v1/ai/status` 得知是否已配置，无法读取 Key。
4. 模型调用会产生独立费用，以 DeepSeek 官方计费为准。默认使用支持 Function Calling 的 `deepseek-chat`。

### AI 接口

```text
GET  /api/v1/ai/status                  是否已配置、模型名称（不返回 Key）
POST /api/v1/ai/chat                    自然语言对话 + 工具调用
POST /api/v1/ai/execute                 用户确认后执行破坏性操作
GET  /api/v1/maps/{id}/ai/operations    AI 操作记录
```

### 受限制的地图工具

AI 只能通过以下后端工具操作地图，不直接生成图片或读写数据库：

| 工具 | 作用 |
|---|---|
| `generate_map` | 重新生成整张地图（破坏性，必须二次确认） |
| `modify_terrain` | 局部替换或延伸地形，不重新生成整张地图 |
| `add_river` | 添加河流线要素 |
| `query_map` | 统计尺寸、地形数量、湖泊数量、要素与图层 |
| `validate_map` | 校验 MapDocument 合法性 |

### 工作流程

1. 用户在编辑器右侧打开 AI 助手，输入自然语言。
2. 后端把地图摘要与工具定义发给 DeepSeek，模型返回结构化 `tool_calls`。
3. 后端用 Pydantic 校验工具参数，再在 MapDocument 上执行工具。
4. 非破坏性操作立即把新地图返回前端并应用到画布，标记为「未保存」。
5. `generate_map` 等破坏性操作先返回待确认列表，用户确认后调用 `/ai/execute`。
6. 每次实际操作写入 `ai_operations` 表，前端展示最近操作记录，便于排查。
7. 用户点击保存后，地图才通过 `PUT /maps/{id}` 写入数据库。

### 真实调用测试

配置 Key 后运行：

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_ai_real.py -q -s
```

未配置 Key 时该测试会自动跳过。

前端渲染代码位于 `frontend/src/map/`：

| 文件 | 职责 |
|---|---|
| `MapViewport.js` | 缩放、平移、适配与屏幕 ↔ 地图坐标换算（不依赖 Pixi） |
| `terrainTexture.js` | 将栅格数据转换为带山体阴影的地形纹理 |
| `MapRenderer.js` | PixiJS 渲染器：地形、图层、河流、标记、网格与交互事件 |

## 测试与性能

- 后端：`58 passed`（57 项自动化 + 1 项真实 DeepSeek 调用），覆盖 CRUD、JSON 导入还原、天地图区域导入（含浏览器上传拼接图）、三级地物目录与显隐持久化、保存/加载一致性、异常参数、规则检查、四类导出与 AI 工具调用。
- 浏览器：首页、项目管理、创建页、编辑器均正常渲染；保存、JSON 导入、天地图框选导入、AI 助手、规则开关、PNG/JSON/SVG/GeoJSON 导出均通过实际点击验证，控制台无错误。
- 512×512（262,144 格）性能：后端读取约 1.6 秒，规则检查约 0.29 秒，SVG 导出约 0.21 秒；浏览器加载、缩放、拖动无明显卡顿。

## 部署（GitHub + Vercel + Render）

仓库已提供 `render.yaml` 与 `frontend/vercel.json`，可直接从 Git 仓库导入。

### 1. GitHub

```powershell
git add .
git commit -m "feat: complete WorldForge V1.0"
git branch -M main
git remote add origin https://github.com/<你的账号>/WorldForge.git
git push -u origin main
```

`frontend/node_modules`、`frontend/dist`、`backend/.venv`、`backend/data/*.db`、`.env` 均不应提交。

### 2. Render（后端）

`render.yaml` 默认使用 `free` 演示实例，部署后自动创建服务。需要配置：

| 变量 | 值 |
|---|---|
| `ALLOWED_ORIGINS` | 前端域名，例如 `https://worldforge-1.onrender.com`（多个用逗号分隔） |
| `DEEPSEEK_API_KEY` | 你的 DeepSeek Key |
| `TIANDITU_KEY` | 天地图浏览器端 Key |
| `TIANDITU_REFERER` | 天地图域名白名单中的线上前端地址 |

部署完成后访问：

```text
https://<服务名>.onrender.com/api/v1/health
```

应返回 `{"data":{"status":"ok","service":"worldforge-api"}}`。

> Render Free 实例不支持持久化磁盘，重启或重新部署会清空 SQLite，适合作品集演示。若要长期保存项目，请把 `render.yaml` 改为 `plan: starter` 并添加 1 GB `disk`，将 `WORLDFORGE_DATA_DIR` / `WORLDFORGE_DB_PATH` 指向挂载目录；或迁移到 PostgreSQL。

### 3. Vercel（前端）

在 Vercel 控制台 **Add New → Project**，导入同一仓库：

- Root Directory：`frontend`
- Framework Preset：Vite
- Build Command：`npm run build`
- Output Directory：`dist`
- 环境变量：`VITE_API_BASE_URL=https://<服务名>.onrender.com/api/v1`

部署后访问 Vercel 域名。`vercel.json` 已配置 SPA 回退，直接打开 `/editor/...` 不会 404。

### SQLite 与多实例

当前 SQLite 方案适合本地开发、单实例演示与作品集。多用户、长时间在线或多实例部署应迁移 PostgreSQL，并把 `WORLDFORGE_DB_PATH` 替换为数据库连接配置；数据库迁移不在 V1.0 范围内。

## 环境变量

| 位置 | 变量 | 默认值 | 说明 |
|---|---|---|---|
| backend | `WORLDFORGE_DATA_DIR` | `backend/data` | SQLite 数据目录 |
| backend | `WORLDFORGE_DB_PATH` | `backend/data/worldforge.db` | 数据库文件路径 |
| backend | `ALLOWED_ORIGINS` | 本地 5173 | 允许的前端来源，逗号分隔；Render 必须配置 Vercel 域名 |
| backend | `DEEPSEEK_API_KEY` | 空 | DeepSeek Key，仅后端使用 |
| backend | `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | OpenAI 兼容接口地址 |
| backend | `DEEPSEEK_MODEL` | `deepseek-chat` | 支持 Function Calling 的模型 |
| backend | `TIANDITU_KEY` | 空 | 天地图浏览器端 Key，仅后端使用 |
| backend | `TIANDITU_REFERER` | `https://worldforge-1.onrender.com` | 天地图域名白名单来源 |
| backend | `TIANDITU_MAX_TILES` | `64` | 单次区域导入最多瓦片数 |
| frontend | `VITE_API_BASE_URL` | `/api/v1` | 前端 API 基础路径；Vercel 填 Render 完整地址 |

## 页面路由

| 页面 | 路由 |
|---|---|
| 首页 | `/` |
| 项目管理 | `/projects` |
| 地图创建 | `/create`（可带 `?projectId=`） |
| 地图编辑器 | `/editor/:projectId` |

## 项目文档

- [产品需求文档 PRD](docs/PRD.md)
- [技术架构文档 TECH](docs/TECH.md)
- [数据库与地图数据设计 DATABASE](docs/DATABASE.md)
- [接口设计文档 API](docs/API.md)
- [版本规划 ROADMAP](docs/ROADMAP.md)

## 开发约定

- 前后端分离；路由层只负责 HTTP 参数与响应，业务逻辑放在 `services/`。
- 地图文档结构以 `docs/DATABASE.md` 为唯一契约，渲染层不作为持久化数据源。
- 地图渲染由 PixiJS 完成：栅格地形使用单张纹理，不使用大量 DOM 或逐格显示对象。
- 视口数学与渲染器分离，不依赖 Vue；Vue 只负责状态、面板与鼠标坐标展示。
- 随机生成必须使用显式种子，保证可复现。
- 不实现 PRD 范围外的 NPC、剧情与多人协作功能；AI 只能通过后端定义的地图工具修改数据，不直接操作数据库。
