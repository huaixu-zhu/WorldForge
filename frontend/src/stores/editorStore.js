import { computed, reactive } from 'vue'
import { TOOL_MAP } from '@/constants/tools'
import { projectStore } from './projectStore'
import { delay } from '@/utils/format'

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

const state = reactive({
  loaded: false,
  projectId: '',
  projectName: '',
  width: 0,
  height: 0,
  seed: null,
  mode: 'blank',
  params: {},
  layers: [],
  features: [],

  toolKey: 'brush',
  activeTerrain: 'plain',
  brushSize: 3,
  zoom: 100,
  gridVisible: true,
  cursor: { x: null, y: null },

  selectedFeatureId: null,
  activeLayerId: 'layer-terrain',

  dirty: false,
  saving: false,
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
  return state.dirty ? '未保存' : '已保存'
})
const statusTone = computed(() => {
  if (state.saving) return 'saving'
  return state.dirty ? 'dirty' : 'saved'
})

function load(project) {
  Object.assign(state, {
    loaded: true,
    projectId: project.id,
    projectName: project.name,
    width: project.width,
    height: project.height,
    seed: project.seed,
    mode: project.mode,
    params: { ...(project.params || {}) },
    layers: clone(project.layers || []),
    features: clone(project.features || []),
    toolKey: 'brush',
    activeTerrain: 'plain',
    brushSize: 3,
    zoom: 100,
    gridVisible: true,
    cursor: { x: null, y: null },
    selectedFeatureId: null,
    activeLayerId: 'layer-terrain',
    dirty: false,
    saving: false,
    lastSavedAt: project.updatedAt,
    lastAction: '',
    historyIndex: 0,
    historyLength: 0,
  })
}

function recordEdit(label) {
  state.historyLength = state.historyIndex + 1
  state.historyIndex = state.historyLength
  state.dirty = true
  state.lastAction = label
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
  state.zoom = zoom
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

function addMarker(x, y) {
  const count = state.features.filter((feature) => feature.type === 'marker').length + 1
  const feature = {
    id: `feature-marker-${Date.now().toString(36)}`,
    type: 'marker',
    name: `新城市 ${count}`,
    layerId: 'layer-annotation',
    geometry: { type: 'Point', coordinates: [[x, y]] },
    properties: { kind: '城市', population: '—' },
  }
  state.features.push(feature)
  state.selectedFeatureId = feature.id
  recordEdit('放置城市标记')
  return feature
}

function renameFeature(id, name) {
  const feature = state.features.find((item) => item.id === id)
  if (!feature || feature.name === name) return
  feature.name = name
  recordEdit('重命名地图要素')
}

function removeFeature(id) {
  const index = state.features.findIndex((feature) => feature.id === id)
  if (index === -1) return false
  state.features.splice(index, 1)
  if (state.selectedFeatureId === id) {
    state.selectedFeatureId = null
  }
  recordEdit('删除地图要素')
  return true
}

function toggleLayerVisibility(id) {
  const layer = state.layers.find((item) => item.id === id)
  if (!layer) return null
  layer.visible = !layer.visible
  state.dirty = true
  return layer
}

function toggleLayerLock(id) {
  const layer = state.layers.find((item) => item.id === id)
  if (!layer) return null
  layer.locked = !layer.locked
  state.dirty = true
  return layer
}

function setLayerOpacity(id, opacity) {
  const layer = state.layers.find((item) => item.id === id)
  if (!layer) return
  layer.opacity = opacity
  state.dirty = true
}

function setActiveLayer(id) {
  state.activeLayerId = id
}

function undo() {
  if (!canUndo.value) return false
  state.historyIndex -= 1
  state.dirty = true
  state.lastAction = '撤销'
  return true
}

function redo() {
  if (!canRedo.value) return false
  state.historyIndex += 1
  state.dirty = true
  state.lastAction = '重做'
  return true
}

async function save() {
  if (state.saving) return false
  state.saving = true
  // UI 阶段使用延时模拟保存请求，后续替换为真实 PUT /maps/{id}
  await delay(650)
  projectStore.updateProject(state.projectId, {
    width: state.width,
    height: state.height,
    seed: state.seed,
    mode: state.mode,
    params: { ...state.params },
    layers: clone(state.layers),
    features: clone(state.features),
  })
  state.saving = false
  state.dirty = false
  state.lastSavedAt = new Date().toISOString()
  return true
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
  load,
  recordEdit,
  setTool,
  setTerrain,
  setBrushSize,
  setZoom,
  setCursor,
  toggleGrid,
  selectFeature,
  addMarker,
  renameFeature,
  removeFeature,
  toggleLayerVisibility,
  toggleLayerLock,
  setLayerOpacity,
  setActiveLayer,
  undo,
  redo,
  save,
}
