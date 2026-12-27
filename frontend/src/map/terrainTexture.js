import { TERRAIN_MAP } from '@/constants/terrain'
import { clamp } from '@/utils/format'

const WATER_TERRAINS = new Set(['deep_ocean', 'shallow_ocean', 'lake'])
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

function terrainColor(terrain) {
  const color = TERRAIN_MAP[terrain]?.color ?? '#5a6474'
  return toRgb(color)
}

/**
 * 将 MapDocument 的栅格数据转换为两张 1 像素 = 1 格的纹理画布：
 * - baseCanvas：除森林外的完整地形（森林处先画草地底色）
 * - forestCanvas：仅森林像素，带透明通道，用于生态图层显隐
 *
 * 使用单张纹理而不是逐格显示对象，避免大地图产生大量绘制对象。
 */
export function buildTerrainCanvases(mapDocument) {
  const { width, height, cells } = mapDocument
  const total = width * height

  if (!Array.isArray(cells) || cells.length !== total) {
    throw new Error('地图栅格数据不完整，无法渲染')
  }

  const seed = Number(mapDocument.generation?.seed) || 1

  const baseCanvas = document.createElement('canvas')
  baseCanvas.width = width
  baseCanvas.height = height
  const baseContext = baseCanvas.getContext('2d')
  const baseImage = baseContext.createImageData(width, height)
  const baseData = baseImage.data

  const forestCanvas = document.createElement('canvas')
  forestCanvas.width = width
  forestCanvas.height = height
  const forestContext = forestCanvas.getContext('2d')
  const forestImage = forestContext.createImageData(width, height)
  const forestData = forestImage.data

  const forestRgb = terrainColor('forest')

  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const index = y * width + x
      const cell = cells[index]
      const terrain = cell?.terrain ?? 'plain'
      const elevation = Number(cell?.elevation) || 0
      const isWater = WATER_TERRAINS.has(terrain)
      const isForest = terrain === 'forest'

      let brightness
      if (isWater) {
        // 水深越浅越亮，形成简单的水深层次
        brightness = 0.78 + elevation * 0.9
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

      const rgb = terrainColor(isForest ? 'grassland' : terrain)
      const offset = index * 4
      baseData[offset] = clamp(rgb.r * brightness, 0, 255)
      baseData[offset + 1] = clamp(rgb.g * brightness, 0, 255)
      baseData[offset + 2] = clamp(rgb.b * brightness, 0, 255)
      baseData[offset + 3] = 255

      if (isForest) {
        forestData[offset] = clamp(forestRgb.r * brightness, 0, 255)
        forestData[offset + 1] = clamp(forestRgb.g * brightness, 0, 255)
        forestData[offset + 2] = clamp(forestRgb.b * brightness, 0, 255)
        forestData[offset + 3] = 235
      }
    }
  }

  baseContext.putImageData(baseImage, 0, 0)
  forestContext.putImageData(forestImage, 0, 0)

  return { baseCanvas, forestCanvas }
}
