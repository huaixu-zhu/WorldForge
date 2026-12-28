/**
 * 统一 API 客户端
 * 开发环境通过 Vite 代理把 /api 转发到 FastAPI（见 vite.config.js）。
 * 业务接口在后续任务中逐步补充，这里只提供请求封装与健康检查。
 */

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'

export { API_BASE_URL }

export class ApiError extends Error {
  constructor(message, options = {}) {
    super(message)
    this.name = 'ApiError'
    this.code = options.code || 'REQUEST_FAILED'
    this.status = options.status || 0
    this.details = options.details || []
  }
}

async function parseError(response) {
  try {
    const payload = await response.json()
    const error = payload?.error || {}
    return new ApiError(error.message || '请求失败，请稍后重试', {
      code: error.code,
      status: response.status,
      details: error.details,
    })
  } catch {
    return new ApiError(`请求失败（HTTP ${response.status}）`, { status: response.status })
  }
}

/**
 * 发送请求并解包统一响应结构中的 data 字段
 * @param {string} path 以 / 开头的接口路径，例如 '/health'
 * @param {{ method?: string, body?: unknown, signal?: AbortSignal }} options
 */
export async function request(path, { method = 'GET', body, signal } = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  })

  if (!response.ok) {
    throw await parseError(response)
  }

  if (response.status === 204) {
    return null
  }

  const payload = await response.json()
  return payload.data
}

/**
 * 下载二进制响应（导出接口），错误仍按统一 JSON 结构解析。
 * @param {string} path
 * @param {{ method?: string, body?: unknown, signal?: AbortSignal }} options
 * @returns {Promise<{ blob: Blob, filename: string | null }>}
 */
export async function requestBlob(path, { method = 'GET', body, signal } = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  })

  if (!response.ok) {
    throw await parseError(response)
  }

  const disposition = response.headers.get('Content-Disposition') || ''
  const encoded = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  const plain = disposition.match(/filename="?([^";]+)"?/i)
  let filename = plain?.[1] || null
  if (encoded?.[1]) {
    try {
      filename = decodeURIComponent(encoded[1])
    } catch {
      filename = encoded[1]
    }
  }

  return { blob: await response.blob(), filename }
}

/** 健康检查：用于确认后端服务与代理是否连通 */
export function getHealth() {
  return request('/health')
}
