import { computed, reactive } from 'vue'
import { DEFAULT_GENERATION } from '@/constants/generation'
import { hashHue } from '@/utils/format'

const STORAGE_KEY = 'worldforge.projects.v2'

export const DEFAULT_LAYERS = [
  { id: 'layer-terrain', name: '地形', type: 'terrain', visible: true, locked: false, opacity: 1 },
  { id: 'layer-water', name: '水文', type: 'water', visible: true, locked: false, opacity: 1 },
  { id: 'layer-ecology', name: '生态', type: 'ecology', visible: true, locked: false, opacity: 1 },
  { id: 'layer-annotation', name: '标注', type: 'annotation', visible: true, locked: false, opacity: 1 },
]

function buildDefaultFeatures(width, height) {
  const scaleX = (ratio) => Math.round(width * ratio)
  const scaleY = (ratio) => Math.round(height * ratio)

  return [
    {
      id: 'feature-river-001',
      type: 'river',
      name: '青河',
      layerId: 'layer-water',
      geometry: {
        type: 'LineString',
        coordinates: [
          [scaleX(0.16), scaleY(0.22)],
          [scaleX(0.3), scaleY(0.36)],
          [scaleX(0.44), scaleY(0.55)],
          [scaleX(0.62), scaleY(0.7)],
        ],
      },
      properties: { river_order: 1, length_cells: Math.round(width * 0.5) },
    },
    {
      id: 'feature-river-002',
      type: 'river',
      name: '灰水河',
      layerId: 'layer-water',
      geometry: {
        type: 'LineString',
        coordinates: [
          [scaleX(0.72), scaleY(0.26)],
          [scaleX(0.68), scaleY(0.46)],
          [scaleX(0.74), scaleY(0.66)],
        ],
      },
      properties: { river_order: 2, length_cells: Math.round(width * 0.26) },
    },
    {
      id: 'feature-marker-001',
      type: 'marker',
      name: '白港',
      layerId: 'layer-annotation',
      geometry: {
        type: 'Point',
        coordinates: [[scaleX(0.33), scaleY(0.68)]],
      },
      properties: { kind: '港口城市', population: '12,000' },
    },
  ]
}

function createId(prefix = 'prj') {
  return `${prefix}-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
}

function createProjectRecord({
  name,
  description = '',
  width = 256,
  height = 256,
  mode = 'blank',
  seed = null,
  params = null,
  createdAt = new Date().toISOString(),
}) {
  return {
    id: createId(),
    name,
    description,
    width,
    height,
    mode,
    seed,
    params: params ? { ...params } : { ...DEFAULT_GENERATION },
    features: buildDefaultFeatures(width, height),
    layers: DEFAULT_LAYERS.map((layer) => ({ ...layer })),
    hue: hashHue(name),
    createdAt,
    updatedAt: createdAt,
  }
}

const SAMPLE_PROJECTS = [
  createProjectRecord({
    name: '北境大陆',
    description: '奇幻长篇《霜火纪元》的主舞台，包含极北冰原与两条主要水系。',
    width: 512,
    height: 512,
    mode: 'random',
    seed: 202601,
    params: { ...DEFAULT_GENERATION },
    createdAt: '2026-12-19T10:20:00+08:00',
  }),
  createProjectRecord({
    name: '翡翠群岛',
    description: '热带群岛世界，用于桌面战役地图与航行路线设计。',
    width: 256,
    height: 256,
    mode: 'random',
    seed: 88421,
    params: { ...DEFAULT_GENERATION, continent_count: 5, ocean_ratio: 0.72, forest_density: 0.62 },
    createdAt: '2026-12-22T15:05:00+08:00',
  }),
  createProjectRecord({
    name: '灰烬荒原',
    description: '后启示录风格大陆，目前只建立了空白底图，等待生成第一版地形。',
    width: 256,
    height: 256,
    mode: 'blank',
    seed: null,
    params: { ...DEFAULT_GENERATION, ocean_ratio: 0.34, forest_density: 0.12 },
    createdAt: '2026-12-25T09:12:00+08:00',
  }),
  createProjectRecord({
    name: '琥珀河谷',
    description: '温带河谷区域地图，用于小说第二卷的地形参考。',
    width: 512,
    height: 256,
    mode: 'random',
    seed: 130477,
    params: { ...DEFAULT_GENERATION, continent_count: 1, ocean_ratio: 0.28, mountain_density: 0.3 },
    createdAt: '2026-12-26T20:40:00+08:00',
  }),
]

SAMPLE_PROJECTS[0].updatedAt = '2026-12-27T09:40:00+08:00'
SAMPLE_PROJECTS[1].updatedAt = '2026-12-26T22:15:00+08:00'
SAMPLE_PROJECTS[2].updatedAt = '2026-12-25T09:30:00+08:00'
SAMPLE_PROJECTS[3].updatedAt = '2026-12-26T21:05:00+08:00'

function loadProjects() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed) && parsed.length >= 0) {
        return parsed
      }
    }
  } catch (error) {
    console.warn('[WorldForge] 读取本地项目失败，使用示例数据', error)
  }
  return SAMPLE_PROJECTS
}

const state = reactive({
  projects: loadProjects(),
})

function persist() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.projects))
  } catch (error) {
    console.warn('[WorldForge] 项目写入本地存储失败', error)
  }
}

const projects = computed(() =>
  [...state.projects].sort((a, b) => new Date(b.updatedAt) - new Date(a.updatedAt)),
)

function getProject(id) {
  return state.projects.find((project) => project.id === id) ?? null
}

function createProject(payload) {
  const project = createProjectRecord({
    ...payload,
    name: payload.name.trim(),
    description: (payload.description || '').trim(),
  })
  state.projects.push(project)
  persist()
  return project
}

function updateProject(id, patch) {
  const project = getProject(id)
  if (!project) return null
  Object.assign(project, patch)
  project.updatedAt = new Date().toISOString()
  persist()
  return project
}

function touchProject(id) {
  const project = getProject(id)
  if (!project) return null
  project.updatedAt = new Date().toISOString()
  persist()
  return project
}

function deleteProject(id) {
  const index = state.projects.findIndex((project) => project.id === id)
  if (index === -1) return false
  state.projects.splice(index, 1)
  persist()
  return true
}

export const projectStore = {
  state,
  projects,
  getProject,
  createProject,
  updateProject,
  touchProject,
  deleteProject,
  buildDefaultFeatures,
}
