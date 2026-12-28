import { API_BASE_URL, request } from './api'

const TIANDITU_HOSTS = ['t0', 't1', 't2', 't3', 't4', 't5', 't6', 't7']

/** 后端代理瓦片地址，Key 只在后端使用（本地开发路径）。 */
export function tiandituTileUrl(layer) {
  return `${API_BASE_URL}/tianditu/tiles/${layer}/{z}/{x}/{y}`
}

/** 浏览器直连天地图瓦片地址（线上部署路径，需浏览器端 Key）。 */
export function tiandituDirectTileUrl(layer, key) {
  return (
    `https://{s}.tianditu.gov.cn/${layer}_w/wmts` +
    '?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0' +
    `&LAYER=${layer}&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles` +
    `&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&tk=${key}`
  )
}

export function tiandituSubdomains() {
  return TIANDITU_HOSTS
}

export function fetchTiandituStatus() {
  return request('/tianditu/status')
}

export function fetchImportPlan(payload) {
  return request('/tianditu/plan', { method: 'POST', body: payload })
}

export function importTiandituRegion(payload) {
  return request('/tianditu/import', { method: 'POST', body: payload })
}
