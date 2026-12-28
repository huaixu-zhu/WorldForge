import {
  TERRAIN_MAP,
  isTerrainVisible,
} from '@/constants/terrain'
import { clamp } from '@/utils/format'

const colorCache = new Map()

function toRgb(hex) {
  if (colorCache.has(hex)) return colorCache.get(hex)
  const value = Number.parseInt(hex.replace('#', ''), 16)
  const rgb = {
    r: (value >> 16) & 0xff,
    g: (value >> 8) & 0xff,
    b: value & 0xff,
  }
  colorCache.set(hex, rgb)
  return rgb
}

/** 稳定的伪随机数，用于给纹理加入细微颗粒感 */
function grainOf(index, seed) {
  let hash = (index + 1) * 374761393 + seed * 668265263
  hash = (hash ^ (hash >>> 13)) * 1274126177
  hash ^= hash >>> 16
  return ((hash >>> 0) % 1000) / 1000
}

function rgbOf(terrain) {
  return toRgb(TERRAIN_MAP[terrain]?.color ?? '#4B5568')
}

/**
 * 把 MapDocument 栅格转换为 1 像素 = 1 格的地物纹理。
 * 三级地物按 terrain_visibility 决定是否绘制；隐藏格输出透明像素，
 * 从而由画布背景透出，不修改底层数据。
 */
export function buildTerrainCanvas(mapDocument, visibility = {}) {
  const { width, height, cells } = mapDocument
  const total = width * height

  if (!Array.isArray(cells) || cells.length !== total) {
    throw new Error('地图栅格数据不完整，无法渲染')
  }

  const seed = Number(mapDocument.generation?.seed) || 1
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const context = canvas.getContext('2d')
  const image = context.createImageData(width, height)
  const data = image.data

  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const index = y * width + x
      const cell = cells[index]
      const terrain = cell?.terrain ?? 'land_flat_dry_farmland'
      const elevation = Number(cell?.elevation) || 0
      const offset = index * 4

      if (!isTerrainVisible(visibility, terrain)) {
        data[offset + 3] = 0
        continue
      }

      const entry = TERRAIN_MAP[terrain]
      const isWater = entry?.level1 === 'water'
      let brightness
      if (isWater) {
        // 水越浅越亮，形成分类表中的深度层次
        brightness = 0.72 + elevation * 0.85
      } else {
        const rightElevation =
          x + 1 < width ? Number(cells[index + 1]?.elevation) || elevation : elevation
        const downElevation =
          y + 1 < height ? Number(cells[index + width]?.elevation) || elevation : elevation
        const slope = elevation - rightElevation + (elevation - downElevation)
        // 西北方向光照，用高度差模拟山体阴影
        brightness = 0.95 + slope * 9 + (elevation - 0.5) * 0.28
      }

      brightness = clamp(brightness + (grainOf(index, seed) - 0.5) * 0.07, 0.55, 1.4)

      const rgb = rgbOf(terrain)
      data[offset] = clamp(rgb.r * brightness, 0, 255)
      data[offset + 1] = clamp(rgb.g * brightness, 0, 255)
      data[offset + 2] = clamp(rgb.b * brightness, 0, 255)
      data[offset + 3] = 255
    }
  }

  context.putImageData(image, 0, 0)
  return canvas
}
