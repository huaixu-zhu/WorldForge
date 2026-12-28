import { computed, markRaw, reactive } from 'vue'
import { TOOL_MAP, VECTOR_MODES, DEFAULT_VECTOR_COLOR } from '@/constants/tools'
import {
  DEFAULT_TERRAIN,
  TERRAIN_BY_INDEX,
  TERRAIN_INDEX,
  TERRAIN_MAP,
  brushShapeOf,
  codesOfGroup,
  isTerrainVisible,
  terrainProfileOf,
} from '@/constants/terrain'
import { brushIndices } from '@/map/brush'
import { decodeDocument, encodeDocument } from '@/map/documentCodec'
import { closeRing, ringArea } from '@/map/geometry'
import { projectStore } from './projectStore'
import { fetchMap, saveMap } from '@/services/mapService'

const CUSTOM_LAYER_ID = 'layer-custom'
const HISTORY_LIMIT = 60
const BASELINE_SCALE = 10000
const STYLE_PROPERTY_KEYS = new Set(['kind', 'fill', 'color'])

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

const state = reactive({
  loaded: false,
  projectId: '',
  mapId: '',
  projectName: '',
  width: 0,
  height: 0,
  seed: null,
  mode: 'blank',
  params: {},

  // MapDocument 视为渲染与编辑的权威数据，使用 markRaw 避免 Vue 深度代理大数组
  document: null,
  docLoading: false,
  docError: '',

  layers: [],
  features: [],
  // 三级地物显隐：键为一级/二级分组 ID 或三级代码
  terrainVisibility: {},

  toolKey: 'brush',
  activeTerrain: DEFAULT_TERRAIN,
  brushSize: 3,
  zoom: 100,
  gridVisible: true,
  cursor: { x: null, y: null },

  // 自定义矢量绘制选项
  vectorMode: 'rect',
  vectorFill: true,
  vectorColor: DEFAULT_VECTOR_COLOR,

  selectedFeatureId: null,
  activeLayerId: 'layer-terrain',

  dirty: false,
  saving: false,
  saveError: '',
  lastSavedAt: null,
  lastAction: '',
  historyIndex: 0,
  historyLength: 0,
  // 结构性变化（撤销、AI 整图替换）触发画布重建地物纹理
  revision: 0,
})

const canUndo = computed(() => state.historyIndex > 0)
const canRedo = computed(() => state.historyIndex < state.historyLength)
const currentTool = computed(() => TOOL_MAP[state.toolKey] ?? TOOL_MAP.select)
const selectedFeature = computed(
  () => state.features.find((feature) => feature.id === state.selectedFeatureId) ?? null,
)
const regionFeatures = computed(() =>
  state.features.filter((feature) => feature.type === 'region'),
)
const vectorFieldKeys = computed(() => {
  const keys = new Set()
  regionFeatures.value.forEach((feature) => {
    Object.keys(feature.properties || {}).forEach((key) => {
      if (!STYLE_PROPERTY_KEYS.has(key)) keys.add(key)
    })
  })
  return [...keys]
})
const zoomLabel = computed(() => `${state.zoom}%`)
const statusLabel = computed(() => {
  if (state.saving) return '保存中'
  if (state.saveError) return '保存失败'
  return state.dirty ? '未保存' : '已保存'
})
const statusTone = computed(() => {
  if (state.saving) return 'saving'
  if (state.saveError) return 'dirty'
  return state.dirty ? 'dirty' : 'saved'
})

// 打开项目时的地物基线，橡皮擦据此恢复，撤销栈按差异回放
let baseline = null
let stroke = null
let history = []
let historyIndex = 0

function captureBaseline(document) {
  const total = document.width * document.height
  const terrain = new Uint16Array(total)
  const elevation = new Uint16Array(total)
  const moisture = new Uint16Array(total)

  document.cells.forEach((cell, index) => {
    terrain[index] = TERRAIN_INDEX[cell.terrain] ?? TERRAIN_INDEX[DEFAULT_TERRAIN] ?? 0
    elevation[index] = Math.min(
      BASELINE_SCALE,
      Math.max(0, Math.round((Number(cell.elevation) || 0) * BASELINE_SCALE)),
    )
    moisture[index] = Math.min(
      BASELINE_SCALE,
      Math.max(0, Math.round((Number(cell.moisture) || 0) * BASELINE_SCALE)),
    )
  })

  return { terrain, elevation, moisture }
}

function baselineValueAt(index) {
  if (!baseline || index < 0 || index >= baseline.terrain.length) return null
  return {
    terrain: TERRAIN_BY_INDEX[baseline.terrain[index]] ?? DEFAULT_TERRAIN,
    elevation: baseline.elevation[index] / BASELINE_SCALE,
    moisture: baseline.moisture[index] / BASELINE_SCALE,
  }
}

function ensureCustomLayer() {
  if (state.layers.some((layer) => layer.id === CUSTOM_LAYER_ID)) return
  state.layers.push({
    id: CUSTOM_LAYER_ID,
    name: '自定义矢量',
    type: 'custom',
    visible: true,
    locked: false,
    opacity: 1,
    sort_order: 3,
  })
}

function resetHistory() {
  history = []
  historyIndex = 0
  state.historyIndex = 0
  state.historyLength = 0
  stroke = null
}

function syncHistory() {
  state.historyIndex = historyIndex
  state.historyLength = history.length
}

function pushHistory(entry) {
  history.length = historyIndex
  history.push(entry)
  if (history.length > HISTORY_LIMIT) {
    history.shift()
  }
  historyIndex = history.length
  syncHistory()
}

function applyCellValues(indices, values) {
  const cells = state.document?.cells
  if (!cells) return
  indices.forEach((index, position) => {
    const cell = cells[index]
    const value = values[position]
    if (!cell || !value) return
    cell.terrain = value.terrain
    cell.elevation = value.elevation
    cell.moisture = value.moisture
  })
  state.revision += 1
}

function applyFeatureSnapshot(features) {
  state.features = clone(features)
  if (
    state.selectedFeatureId &&
    !state.features.some((feature) => feature.id === state.selectedFeatureId)
  ) {
    state.selectedFeatureId = null
  }
}

/**
 * 从后端加载项目与地图，打开项目即恢复完整地图状态。
 * 项目不存在时抛出异常（由页面展示 404），地图读取失败则写入 docError。
 */
async function loadProject(projectId) {
  Object.assign(state, {
    loaded: true,
    projectId,
    mapId: '',
    projectName: '',
    width: 0,
    height: 0,
    seed: null,
    mode: 'blank',
    params: {},
    document: null,
    docLoading: true,
    docError: '',
    layers: [],
    features: [],
    terrainVisibility: {},
    toolKey: 'brush',
    activeTerrain: DEFAULT_TERRAIN,
    brushSize: 3,
    zoom: 100,
    gridVisible: true,
    cursor: { x: null, y: null },
    vectorMode: 'rect',
    vectorFill: true,
    vectorColor: DEFAULT_VECTOR_COLOR,
    selectedFeatureId: null,
    activeLayerId: 'layer-terrain',
    dirty: false,
    saving: false,
    saveError: '',
    lastSavedAt: null,
    lastAction: '',
    historyIndex: 0,
    historyLength: 0,
    revision: 0,
  })
  baseline = null
  resetHistory()

  try {
    const project = await projectStore.fetchProject(projectId)
    Object.assign(state, {
      projectName: project.name,
      mapId: project.map_id,
      width: project.width,
      height: project.height,
      lastSavedAt: project.updated_at,
    })

    try {
      const payload = await fetchMap(project.map_id)
      await applyDocument(payload.map_data)
      state.lastSavedAt = payload.updated_at
    } catch (error) {
      console.error('[WorldForge] 地图数据加载失败', error)
      state.docError = error?.message || '地图数据加载失败'
    }

    return project
  } finally {
    state.docLoading = false
  }
}

/** 地图加载失败后的重试入口 */
async function loadDocument() {
  if (!state.mapId || state.docLoading) return

  state.docLoading = true
  state.docError = ''

  try {
    const payload = await fetchMap(state.mapId)
    await applyDocument(payload.map_data)
    state.lastSavedAt = payload.updated_at
  } catch (error) {
    console.error('[WorldForge] 地图数据加载失败', error)
    state.docError = error?.message || '地图数据加载失败'
  } finally {
    state.docLoading = false
  }
}

/** 后端返回紧凑栅格，先解码为逐格数组再交给渲染与编辑逻辑 */
async function applyDocument(payload) {
  let document
  try {
    document = await decodeDocument(payload)
  } catch (error) {
    console.error('[WorldForge] 地图栅格解码失败', error)
    state.docError = error?.message || '地图数据解码失败'
    return
  }

  if (!Array.isArray(document.cells)) {
    state.docError = '地图数据结构不完整，无法渲染'
    return
  }

  state.document = markRaw(document)
  state.width = document.width
  state.height = document.height
  state.seed = document.generation?.seed ?? state.seed
  state.mode = document.generation?.mode ?? state.mode
  state.params = { ...(document.generation?.parameters || state.params) }
  state.layers = Array.isArray(document.layers) ? clone(document.layers) : state.layers
  state.features = Array.isArray(document.features) ? clone(document.features) : []
  state.terrainVisibility = { ...(document.terrain_visibility || {}) }
  state.selectedFeatureId = null
  state.cursor = { x: null, y: null }
  state.zoom = 100
  state.dirty = false
  state.saveError = ''
  state.lastAction = ''
  state.revision += 1
  ensureCustomLayer()
  baseline = captureBaseline(state.document)
  resetHistory()
}

/** AI 工具返回的新地图直接应用到画布，标记为未保存，等待用户确认保存 */
async function applyAiDocument(payload) {
  let document
  try {
    document = await decodeDocument(payload)
  } catch (error) {
    console.error('[WorldForge] AI 地图栅格解码失败', error)
    return false
  }
  if (!Array.isArray(document.cells)) return false

  state.document = markRaw(document)
  state.width = document.width
  state.height = document.height
  state.seed = document.generation?.seed ?? state.seed
  state.mode = document.generation?.mode ?? state.mode
  state.params = { ...(document.generation?.parameters || {}) }
  state.layers = Array.isArray(document.layers) ? clone(document.layers) : state.layers
  state.features = Array.isArray(document.features) ? clone(document.features) : []
  state.terrainVisibility = { ...(document.terrain_visibility || {}) }
  state.selectedFeatureId = null
  state.dirty = true
  state.saveError = ''
  state.lastAction = 'AI 修改地图'
  state.revision += 1
  ensureCustomLayer()
  baseline = captureBaseline(state.document)
  resetHistory()
  return true
}

function setTool(key) {
  const tool = TOOL_MAP[key]
  if (!tool) return null
  state.toolKey = key
  if (tool.terrain) {
    state.activeTerrain = tool.terrain
  }
  return tool
}

function setTerrain(value) {
  if (!TERRAIN_MAP[value]) return
  state.activeTerrain = value
  if (!TOOL_MAP[state.toolKey]?.brush) {
    state.toolKey = 'brush'
  }
}

function setBrushSize(size) {
  state.brushSize = size
}

function setVectorMode(mode) {
  if (VECTOR_MODES.some((item) => item.key === mode)) {
    state.vectorMode = mode
  }
}

function setVectorFill(fill) {
  state.vectorFill = Boolean(fill)
}

function setVectorColor(color) {
  state.vectorColor = color
}

function setZoom(zoom) {
  const next = Math.round(Number(zoom))
  if (Number.isFinite(next)) {
    state.zoom = next
  }
}

function setCursor(x, y) {
  state.cursor = { x, y }
}

function toggleGrid() {
  state.gridVisible = !state.gridVisible
}

function selectFeature(id) {
  state.selectedFeatureId = id
}

function markDirty() {
  state.dirty = true
  state.saveError = ''
}

/* ------------------------------ 地物绘制 ------------------------------ */

function beginStroke(mode) {
  if (!state.document) return false
  stroke = { mode: mode === 'erase' ? 'erase' : 'paint', changes: new Map() }
  if (stroke.mode === 'paint' && !isTerrainVisible(state.terrainVisibility, state.activeTerrain)) {
    setTerrainCodeVisibility(state.activeTerrain, true)
  }
  return true
}

/**
 * 在格坐标 (cellX, cellY) 处落笔，from 为上一点，用于连续拖动与长条笔刷。
 * 返回本次真正被修改的格子索引，交由渲染器做局部纹理更新。
 */
function paintStroke(cellX, cellY, fromX, fromY) {
  if (!stroke || !state.document) return []
  const { width, height, cells } = state.document
  const shape = stroke.mode === 'erase' ? 'round' : brushShapeOf(state.activeTerrain)
  const [targetElevation, targetMoisture] = terrainProfileOf(state.activeTerrain)
  const indices = brushIndices({
    shape,
    size: state.brushSize,
    from: { x: fromX, y: fromY },
    to: { x: cellX, y: cellY },
    width,
    height,
  })

  const changed = []
  indices.forEach((index) => {
    const cell = cells[index]
    if (!cell) return
    const before = {
      terrain: cell.terrain,
      elevation: cell.elevation,
      moisture: cell.moisture,
    }
    const after =
      stroke.mode === 'erase'
        ? baselineValueAt(index) ?? {
            terrain: DEFAULT_TERRAIN,
            elevation: 0.5,
            moisture: 0.5,
          }
        : {
            terrain: state.activeTerrain,
            elevation: targetElevation,
            moisture: targetMoisture,
          }

    if (
      before.terrain === after.terrain &&
      Math.abs(before.elevation - after.elevation) < 0.0001 &&
      Math.abs(before.moisture - after.moisture) < 0.0001
    ) {
      return
    }

    cell.terrain = after.terrain
    cell.elevation = after.elevation
    cell.moisture = after.moisture
    if (!stroke.changes.has(index)) {
      stroke.changes.set(index, { before, after })
    }
    changed.push(index)
  })

  if (changed.length) {
    markDirty()
    state.lastAction = stroke.mode === 'erase' ? '擦除地物' : '绘制地物'
  }
  return changed
}

function endStroke() {
  if (!stroke) return 0
  const entries = [...stroke.changes.entries()]
  stroke = null
  if (!entries.length) return 0

  pushHistory({
    kind: 'cells',
    indices: entries.map(([index]) => index),
    before: entries.map(([, value]) => value.before),
    after: entries.map(([, value]) => value.after),
  })
  return entries.length
}

/* ------------------------------ 矢量要素 ------------------------------ */

function createFeatureId() {
  return `vector-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`
}

function commitFeatureEdit(mutator, label) {
  const before = clone(state.features)
  mutator()
  state.features = [...state.features]
  pushHistory({ kind: 'features', before, after: clone(state.features) })
  markDirty()
  state.lastAction = label
}

/** 由画布绘制结果创建面要素，coordinates 为闭合外环 */
function addVectorFeature({ mode, coordinates }) {
  if (!Array.isArray(coordinates) || coordinates.length < 4) return null
  ensureCustomLayer()

  const ring = closeRing(coordinates)
  if (ring.length < 4 || ringArea(ring) < 0.5) return null

  const modeLabel = VECTOR_MODES.find((item) => item.key === mode)?.label ?? '区域'
  const index = regionFeatures.value.length + 1
  const feature = {
    id: createFeatureId(),
    type: 'region',
    name: `自定义区域 ${index}`,
    layer_id: CUSTOM_LAYER_ID,
    geometry: { type: 'Polygon', coordinates: [ring] },
    properties: {
      kind: modeLabel,
      fill: state.vectorFill ? 'solid' : 'hollow',
      color: state.vectorColor,
      note: '',
    },
  }

  commitFeatureEdit(() => {
    state.features.push(feature)
  }, '创建矢量区域')
  state.selectedFeatureId = feature.id
  state.activeLayerId = CUSTOM_LAYER_ID
  return feature
}

function removeFeature(id) {
  const feature = state.features.find((item) => item.id === id)
  if (!feature) return false
  commitFeatureEdit(() => {
    state.features = state.features.filter((item) => item.id !== id)
  }, '删除要素')
  if (state.selectedFeatureId === id) {
    state.selectedFeatureId = null
  }
  return true
}

function renameFeature(id, name) {
  const feature = state.features.find((item) => item.id === id)
  if (!feature) return false
  const nextName = String(name || '').trim()
  if (!nextName || nextName === feature.name) return false
  commitFeatureEdit(() => {
    const target = state.features.find((item) => item.id === id)
    if (target) target.name = nextName
  }, '重命名要素')
  return true
}

function setFeatureProperty(id, key, value) {
  const feature = state.features.find((item) => item.id === id)
  if (!feature || !key) return false
  if (feature.properties?.[key] === value) return false
  commitFeatureEdit(() => {
    const target = state.features.find((item) => item.id === id)
    if (target) {
      target.properties = { ...(target.properties || {}), [key]: value }
    }
  }, '修改要素属性')
  return true
}

/** 新增属性字段：写入全部矢量区域，保持属性表列稳定 */
function addVectorField(name) {
  const key = String(name || '').trim()
  if (!key || STYLE_PROPERTY_KEYS.has(key)) return false
  if (vectorFieldKeys.value.includes(key)) return false
  if (!regionFeatures.value.length) return false

  commitFeatureEdit(() => {
    state.features.forEach((feature) => {
      if (feature.type !== 'region') return
      if (feature.properties?.[key] !== undefined) return
      feature.properties = { ...(feature.properties || {}), [key]: '' }
    })
  }, '新增属性字段')
  return true
}

function deleteVectorField(name) {
  if (!name || STYLE_PROPERTY_KEYS.has(name)) return false
  if (!regionFeatures.value.some((feature) => feature.properties?.[name] !== undefined)) {
    return false
  }

  commitFeatureEdit(() => {
    state.features.forEach((feature) => {
      if (feature.type !== 'region') return
      if (!feature.properties || feature.properties[name] === undefined) return
      const next = { ...feature.properties }
      delete next[name]
      feature.properties = next
    })
  }, '删除属性字段')
  return true
}

/* ------------------------------ 图层与显隐 ------------------------------ */

function toggleLayerVisibility(id) {
  const layer = state.layers.find((item) => item.id === id)
  if (!layer) return null
  layer.visible = !layer.visible
  markDirty()
  return layer
}

function toggleLayerLock(id) {
  const layer = state.layers.find((item) => item.id === id)
  if (!layer) return null
  layer.locked = !layer.locked
  markDirty()
  return layer
}

function setLayerOpacity(id, opacity) {
  const layer = state.layers.find((item) => item.id === id)
  if (!layer) return
  layer.opacity = opacity
  markDirty()
}

function setActiveLayer(id) {
  state.activeLayerId = id
}

/**
 * 设置地物显隐：
 * - 一级/二级分组：同时设置该分组与全部下级三级代码
 * - 三级代码：只设置自身
 */
function setTerrainVisibility(nodeId, visible) {
  const next = { ...state.terrainVisibility }
  const codes = codesOfGroup(nodeId)
  next[nodeId] = visible
  codes.forEach((code) => {
    next[code] = visible
  })
  state.terrainVisibility = next
  markDirty()
}

function toggleTerrainVisibility(nodeId) {
  const currentlyVisible = state.terrainVisibility[nodeId] !== false
  setTerrainVisibility(nodeId, !currentlyVisible)
}

/** 单独切换三级地物；重新勾选时同时打开其二级与一级分组 */
function setTerrainCodeVisibility(code, visible) {
  const terrain = TERRAIN_MAP[code]
  const next = { ...state.terrainVisibility, [code]: visible }
  if (visible && terrain) {
    if (next[terrain.level2] === false) next[terrain.level2] = true
    if (next[terrain.level1] === false) next[terrain.level1] = true
  }
  state.terrainVisibility = next
  markDirty()
}

function resetTerrainVisibility() {
  state.terrainVisibility = {}
  markDirty()
}

/* ------------------------------ 撤销 / 重做 ------------------------------ */

function undo() {
  if (historyIndex <= 0) return false
  const entry = history[historyIndex - 1]
  historyIndex -= 1
  if (entry.kind === 'cells') {
    applyCellValues(entry.indices, entry.before)
  } else {
    applyFeatureSnapshot(entry.before)
  }
  syncHistory()
  markDirty()
  state.lastAction = '撤销'
  return true
}

function redo() {
  if (historyIndex >= history.length) return false
  const entry = history[historyIndex]
  historyIndex += 1
  if (entry.kind === 'cells') {
    applyCellValues(entry.indices, entry.after)
  } else {
    applyFeatureSnapshot(entry.after)
  }
  syncHistory()
  markDirty()
  state.lastAction = '重做'
  return true
}

/** 将编辑器状态同步为完整 MapDocument（cells 复用引用，不逐格拷贝） */
function buildDocumentSnapshot() {
  const base = state.document
  return {
    ...base,
    map_id: state.mapId,
    name: state.projectName,
    width: state.width,
    height: state.height,
    generation: {
      ...base.generation,
      mode: state.mode,
      seed: state.mode === 'blank' ? null : state.seed,
      generator_version:
        state.mode === 'blank' ? null : (base.generation?.generator_version ?? 'demo-1.0'),
      parameters: state.mode === 'blank' ? {} : { ...state.params },
    },
    layers: clone(state.layers),
    features: clone(state.features),
    terrain_visibility: { ...state.terrainVisibility },
  }
}

/** 网络请求统一使用紧凑栅格文档，百万格地图也只有几 MB */
async function documentPayload() {
  return encodeDocument(buildDocumentSnapshot())
}

async function save() {
  if (state.saving) return false
  if (!state.document || !state.mapId) {
    throw new Error('地图尚未加载完成，无法保存')
  }

  state.saving = true
  state.saveError = ''

  try {
    const payload = await documentPayload()
    const result = await saveMap(state.mapId, payload)

    // 同步已保存内容到编辑器状态，避免保存后重建地形纹理
    Object.assign(state.document, {
      name: payload.name,
      width: payload.width,
      height: payload.height,
      generation: payload.generation,
      layers: payload.layers,
      features: payload.features,
      terrain_visibility: payload.terrain_visibility,
    })
    state.dirty = false
    state.lastSavedAt = result.updated_at
    projectStore.markSaved(state.projectId, result.updated_at)
    return true
  } catch (error) {
    console.error('[WorldForge] 地图保存失败', error)
    state.saveError = error?.message || '地图保存失败'
    throw error
  } finally {
    state.saving = false
  }
}

export const editorStore = {
  state,
  canUndo,
  canRedo,
  currentTool,
  selectedFeature,
  regionFeatures,
  vectorFieldKeys,
  zoomLabel,
  statusLabel,
  statusTone,
  loadProject,
  loadDocument,
  applyDocument,
  applyAiDocument,
  setTool,
  setTerrain,
  setBrushSize,
  setVectorMode,
  setVectorFill,
  setVectorColor,
  setZoom,
  setCursor,
  toggleGrid,
  selectFeature,
  beginStroke,
  paintStroke,
  endStroke,
  addVectorFeature,
  removeFeature,
  renameFeature,
  setFeatureProperty,
  addVectorField,
  deleteVectorField,
  toggleLayerVisibility,
  toggleLayerLock,
  setLayerOpacity,
  setActiveLayer,
  setTerrainVisibility,
  toggleTerrainVisibility,
  setTerrainCodeVisibility,
  resetTerrainVisibility,
  undo,
  redo,
  save,
  buildDocumentSnapshot,
  documentPayload,
}
