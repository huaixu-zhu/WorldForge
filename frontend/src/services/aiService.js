import { request } from './api'

/** DeepSeek 地图助手接口 */

export function getAiStatus() {
  return request('/ai/status')
}

export function chatWithAi({ mapId, message, mapData }) {
  return request('/ai/chat', {
    method: 'POST',
    body: { map_id: mapId, message, map_data: mapData },
  })
}

export function executeAiActions({ mapId, message, actions, mapData }) {
  return request('/ai/execute', {
    method: 'POST',
    body: { map_id: mapId, message, actions, map_data: mapData },
  })
}

export function fetchAiOperations(mapId, limit = 20) {
  return request(`/maps/${mapId}/ai/operations?limit=${limit}`)
}
