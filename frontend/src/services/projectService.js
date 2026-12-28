import { request } from './api'

/** 项目接口：与 docs/API.md 第 2 节对齐 */

export function listProjects(limit = 100) {
  return request(`/projects?limit=${limit}`)
}

export function fetchProject(projectId) {
  return request(`/projects/${projectId}`)
}

export function createProject(payload) {
  return request('/projects', { method: 'POST', body: payload })
}

export function updateProject(projectId, payload) {
  return request(`/projects/${projectId}`, { method: 'PATCH', body: payload })
}

export function deleteProject(projectId) {
  return request(`/projects/${projectId}`, { method: 'DELETE' })
}

export function copyProject(projectId, name = '') {
  return request(`/projects/${projectId}/copy`, {
    method: 'POST',
    body: name ? { name } : {},
  })
}

/** 从导出的 MapDocument JSON 新建项目 */
export function importProject(mapData, { name = '', description = '' } = {}) {
  return request('/projects/import', {
    method: 'POST',
    body: {
      map_data: mapData,
      ...(name ? { name } : {}),
      ...(description ? { description } : {}),
    },
  })
}
