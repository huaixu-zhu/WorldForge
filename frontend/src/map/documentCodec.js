/**
 * 地图栅格编解码：与后端 map_storage 的 compact-2.0 格式一致。
 *
 * - terrain：每格 1 字节，三级地物按目录顺序编码
 * - elevation / moisture：每格 2 字节（小端），按 1/10000 量化
 * - 三个通道分别使用 deflate(zlib) 压缩后 base64
 *
 * 浏览器侧使用 CompressionStream / DecompressionStream，无需引入压缩库。
 * 解码后仍然还原为 cells 数组，编辑、渲染与撤销逻辑保持既有的逐格访问方式。
 */

import { DEFAULT_TERRAIN, TERRAIN_BY_INDEX, TERRAIN_INDEX } from '@/constants/terrain'

const VALUE_SCALE = 10000
const ENCODING = 'zlib+base64'
const CELL_ORDER = 'row_major'

function unsupportedError() {
  return new Error('当前浏览器不支持地图压缩传输，请升级到最新版 Chrome / Edge / Safari')
}

function base64ToBytes(value) {
  const binary = atob(value)
  const bytes = new Uint8Array(binary.length)
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index)
  }
  return bytes
}

function bytesToBase64(bytes) {
  // 一次性展开百万字符会爆栈，按块拼接
  const chunk = 0x8000
  let binary = ''
  for (let offset = 0; offset < bytes.length; offset += chunk) {
    binary += String.fromCharCode(...bytes.subarray(offset, offset + chunk))
  }
  return btoa(binary)
}

async function inflate(bytes) {
  if (typeof DecompressionStream === 'undefined') throw unsupportedError()
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))
  return new Uint8Array(await new Response(stream).arrayBuffer())
}

async function deflate(bytes) {
  if (typeof CompressionStream === 'undefined') throw unsupportedError()
  const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream('deflate'))
  return new Uint8Array(await new Response(stream).arrayBuffer())
}

function quantize(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return 0
  return Math.min(VALUE_SCALE, Math.max(0, Math.round(number * VALUE_SCALE)))
}

export function isCompactDocument(payload) {
  return Boolean(payload && payload.raster && !Array.isArray(payload.cells))
}

/** 把后端返回的紧凑栅格还原为 cells 数组文档 */
export async function decodeDocument(payload) {
  if (!payload || typeof payload !== 'object') {
    throw new Error('地图数据为空')
  }
  if (Array.isArray(payload.cells)) {
    return payload
  }
  if (!payload.raster) {
    throw new Error('地图数据缺少栅格字段')
  }

  const width = Number(payload.width)
  const height = Number(payload.height)
  const total = width * height
  if (!Number.isInteger(width) || !Number.isInteger(height) || total <= 0) {
    throw new Error('地图尺寸无效，无法解码栅格')
  }

  const [terrainBytes, elevationBytes, moistureBytes] = await Promise.all([
    inflate(base64ToBytes(payload.raster.terrain)),
    inflate(base64ToBytes(payload.raster.elevation)),
    inflate(base64ToBytes(payload.raster.moisture)),
  ])

  if (
    terrainBytes.length !== total ||
    elevationBytes.length !== total * 2 ||
    moistureBytes.length !== total * 2
  ) {
    throw new Error('地图栅格通道长度不正确，无法解码')
  }

  const cells = new Array(total)
  for (let index = 0; index < total; index += 1) {
    const offset = index * 2
    cells[index] = {
      terrain: TERRAIN_BY_INDEX[terrainBytes[index]] ?? DEFAULT_TERRAIN,
      elevation: (elevationBytes[offset] | (elevationBytes[offset + 1] << 8)) / VALUE_SCALE,
      moisture: (moistureBytes[offset] | (moistureBytes[offset + 1] << 8)) / VALUE_SCALE,
    }
  }

  const { raster, ...rest } = payload
  return { ...rest, cells }
}

/** 把编辑状态编码为后端可直接入库的紧凑文档 */
export async function encodeDocument(document) {
  const width = Number(document?.width)
  const height = Number(document?.height)
  const cells = document?.cells
  const total = width * height

  if (!Number.isInteger(width) || !Number.isInteger(height) || total <= 0) {
    throw new Error('地图尺寸无效，无法保存')
  }
  if (!Array.isArray(cells) || cells.length !== total) {
    throw new Error('地图栅格数据不完整，无法保存')
  }

  const terrain = new Uint8Array(total)
  const elevation = new Uint8Array(total * 2)
  const moisture = new Uint8Array(total * 2)

  for (let index = 0; index < total; index += 1) {
    const cell = cells[index] || {}
    terrain[index] = TERRAIN_INDEX[cell.terrain] ?? TERRAIN_INDEX[DEFAULT_TERRAIN] ?? 0

    const elevationValue = quantize(cell.elevation)
    const moistureValue = quantize(cell.moisture)
    const offset = index * 2
    elevation[offset] = elevationValue & 0xff
    elevation[offset + 1] = (elevationValue >> 8) & 0xff
    moisture[offset] = moistureValue & 0xff
    moisture[offset + 1] = (moistureValue >> 8) & 0xff
  }

  const [terrainChannel, elevationChannel, moistureChannel] = await Promise.all([
    deflate(terrain),
    deflate(elevation),
    deflate(moisture),
  ])

  const { cells: _cells, raster: _raster, storage_version: _version, ...meta } = document
  return {
    ...meta,
    width,
    height,
    raster: {
      encoding: ENCODING,
      cell_order: CELL_ORDER,
      value_scale: VALUE_SCALE,
      terrain: bytesToBase64(terrainChannel),
      elevation: bytesToBase64(elevationChannel),
      moisture: bytesToBase64(moistureChannel),
    },
  }
}
