import { API_BASE_URL, request } from './api'

export function tiandituTileUrl(layer) {
  return `${API_BASE_URL}/tianditu/tiles/${layer}/{z}/{x}/{y}`
}

export function fetchTiandituStatus() {
  return request('/tianditu/status')
}

export function importTiandituRegion(payload) {
  return request('/tianditu/import', { method: 'POST', body: payload })
}
