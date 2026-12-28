import { computed, reactive } from 'vue'
import {
  copyProject as apiCopyProject,
  createProject as apiCreateProject,
  deleteProject as apiDeleteProject,
  fetchProject as apiFetchProject,
  importProject as apiImportProject,
  listProjects as apiListProjects,
  updateProject as apiUpdateProject,
} from '@/services/projectService'

const state = reactive({
  projects: [],
  loading: false,
  loaded: false,
  error: '',
})

const projects = computed(() =>
  [...state.projects].sort((a, b) => new Date(b.updated_at) - new Date(a.updated_at)),
)

function findProject(id) {
  return state.projects.find((project) => project.id === id) ?? null
}

function upsertProject(project) {
  const index = state.projects.findIndex((item) => item.id === project.id)
  if (index === -1) {
    state.projects.push(project)
  } else {
    state.projects.splice(index, 1, project)
  }
  return project
}

async function fetchProjects() {
  state.loading = true
  state.error = ''
  try {
    state.projects = await apiListProjects()
    state.loaded = true
  } catch (error) {
    console.error('[WorldForge] 项目列表加载失败', error)
    state.error = error?.message || '项目列表加载失败'
  } finally {
    state.loading = false
  }
}

async function fetchProject(id) {
  if (!id) return null
  const project = await apiFetchProject(id)
  return upsertProject(project)
}

async function createProject(payload) {
  const project = await apiCreateProject(payload)
  return upsertProject(project)
}

async function updateProject(id, payload) {
  const project = await apiUpdateProject(id, payload)
  return upsertProject(project)
}

async function copyProject(id, name = '') {
  const project = await apiCopyProject(id, name)
  return upsertProject(project)
}

async function importProject(mapData, options = {}) {
  const project = await apiImportProject(mapData, options)
  return upsertProject(project)
}

async function deleteProject(id) {
  await apiDeleteProject(id)
  const index = state.projects.findIndex((project) => project.id === id)
  if (index !== -1) {
    state.projects.splice(index, 1)
  }
  return true
}

/** 保存地图后同步项目更新时间，保证列表排序与状态一致 */
function markSaved(id, updatedAt) {
  const project = findProject(id)
  if (project && updatedAt) {
    project.updated_at = updatedAt
  }
}

export const projectStore = {
  state,
  projects,
  findProject,
  fetchProjects,
  fetchProject,
  createProject,
  updateProject,
  copyProject,
  importProject,
  deleteProject,
  markSaved,
}
