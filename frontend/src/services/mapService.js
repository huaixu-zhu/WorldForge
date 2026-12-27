import { request, requestBlob } from './api'

/** 地图接口：与 docs/API.md 第 3 节对齐 */

export function fetchMap(mapId) {
  return request(`/maps/${mapId}`)
}

export function saveMap(mapId, mapData) {
  return request(`/maps/${mapId}`, {
    method: 'PUT',
    body: { map_data: mapData },
  })
}

export function generateMap(mapId, config) {
  return request(`/maps/${mapId}/generate`, {
    method: 'POST',
    body: config,
  })
}

/** 规则目录：后端为唯一来源，前端据此渲染规则开关 */
export function fetchMapRules() {
  return request('/map-rules')
}

/** 对当前编辑状态执行规则检查 */
export function checkMap(mapId, mapData, disabledRules = []) {
  return request(`/maps/${mapId}/check`, {
    method: 'POST',
    body: { map_data: mapData, disabled_rules: disabledRules },
  })
}

/** 导出当前编辑状态；PNG 由前端画布生成，其余格式走后端 */
export function exportMapFile(mapId, format, mapData) {
  return requestBlob(`/maps/${mapId}/export/${format}`, {
    method: 'POST',
    body: { map_data: mapData },
  })
}
