import { computed, markRaw, reactive } from 'vue'
import { TOOL_MAP } from '@/constants/tools'
import { DEFAULT_TERRAIN, TERRAIN_MAP, codesOfGroup } from '@/constants/terrain'
import { projectStore } from './projectStore'
import { fetchMap, saveMap } from '@/services/mapService'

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

  selectedFeatureId: null,
  activeLayerId: 'layer-terrain',

  dirty: false,
  saving: false,
  saveError: '',
  lastSavedAt: null,
  lastAction: '',
  historyIndex: 0,
  historyLength: 0,
})

const canUndo = computed(() => state.historyIndex > 0)
const canRedo = computed(() => state.historyIndex < state.historyLength)
const currentTool = computed(() => TOOL_MAP[state.toolKey] ?? TOOL_MAP.select)
const selectedFeature = computed(
  () => state.features.find((feature) => feature.id === state.selectedFeatureId) ?? null,
)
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
    selectedFeatureId: null,
    activeLayerId: 'layer-terrain',
    dirty: false,
    saving: false,
    saveError: '',
    lastSavedAt: null,
    lastAction: '',
    historyIndex: 0,
    historyLength: 0,
  })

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
      applyDocument(payload.map_data)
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
    applyDocument(payload.map_data)
    state.lastSavedAt = payload.updated_at
  } catch (error) {
    console.error('[WorldForge] 地图数据加载失败', error)
    state.docError = error?.message || '地图数据加载失败'
  } finally {
    state.docLoading = false
  }
}

function applyDocument(document) {
  if (!document || !Array.isArray(document.cells)) {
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
  state.historyIndex = 0
  state.historyLength = 0
  state.dirty = false
  state.saveError = ''
  state.lastAction = ''
}

/** AI 工具返回的新地图直接应用到画布，标记为未保存，等待用户确认保存 */
function applyAiDocument(document) {
  if (!document || !Array.isArray(document.cells)) return false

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
  state.activeTerrain = value
  if (!['brush', 'eraser'].includes(state.toolKey)) {
    state.toolKey = 'brush'
  }
}

function setBrushSize(size) {
  state.brushSize = size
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

function renameFeature(id, name) {
  const feature = state.features.find((item) => item.id === id)
  if (!feature) return false
  const nextName = String(name || '').trim()
  if (!nextName || nextName === feature.name) return false
  feature.name = nextName
  markDirty()
  return true
}

function setFeatureProperty(id, key, value) {
  const feature = state.features.find((item) => item.id === id)
  if (!feature || !key) return false
  feature.properties = { ...(feature.properties || {}), [key]: value }
  markDirty()
  return true
}

function undo() {
  if (!canUndo.value) return false
  state.historyIndex -= 1
  markDirty()
  state.lastAction = '撤销'
  return true
}

function redo() {
  if (!canRedo.value) return false
  state.historyIndex += 1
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

async function save() {
  if (state.saving) return false
  if (!state.document || !state.mapId) {
    throw new Error('地图尚未加载完成，无法保存')
  }

  state.saving = true
  state.saveError = ''

  try {
    const snapshot = buildDocumentSnapshot()
    const result = await saveMap(state.mapId, snapshot)

    // 同步已保存内容到编辑器状态，避免保存后重建地形纹理
    Object.assign(state.document, {
      name: snapshot.name,
      width: snapshot.width,
      height: snapshot.height,
      generation: snapshot.generation,
      layers: snapshot.layers,
      features: snapshot.features,
      terrain_visibility: snapshot.terrain_visibility,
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
  setZoom,
  setCursor,
  toggleGrid,
  selectFeature,
  toggleLayerVisibility,
  toggleLayerLock,
  setLayerOpacity,
  setActiveLayer,
  setTerrainVisibility,
  toggleTerrainVisibility,
  setTerrainCodeVisibility,
  resetTerrainVisibility,
  renameFeature,
  setFeatureProperty,
  undo,
  redo,
  save,
  buildDocumentSnapshot,
}
