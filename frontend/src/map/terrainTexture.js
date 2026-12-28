import { TERRAIN_MAP, isTerrainVisible } from '@/constants/terrain'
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
 * 地图栅格纹理绘制器。
 * 1 像素 = 1 格；支持整图重建与局部增量重绘，绘制与擦除时无需重建整张纹理。
 * 三级地物按 terrain_visibility 决定是否绘制，隐藏格输出透明像素。
 */
export class TerrainPainter {
  constructor(mapDocument, visibility = {}) {
    this.document = mapDocument
    this.visibility = visibility ?? {}
    this.seed = Number(mapDocument.generation?.seed) || 1

    const canvas = document.createElement('canvas')
    canvas.width = mapDocument.width
    canvas.height = mapDocument.height
    const context = canvas.getContext('2d')
    this.canvas = canvas
    this.context = context
    this.image = context.createImageData(mapDocument.width, mapDocument.height)
    this.data = this.image.data
    this.buildAll()
  }

  setVisibility(visibility) {
    this.visibility = visibility ?? {}
    this.buildAll()
  }

  /** 重建整张纹理，用于载入、撤销与显隐变化 */
  buildAll() {
    const { width, height } = this.document
    for (let index = 0; index < width * height; index += 1) {
      this.writePixel(index)
    }
    this.context.putImageData(this.image, 0, 0)
  }

  /**
   * 局部重绘：除被修改格本身，还需刷新左侧与上方相邻格，
   * 因为这两格的明暗依赖右侧与下方格的海拔。
   */
  paint(indices) {
    if (!indices?.length) return false
    const { width, height } = this.document
    let minX = width
    let minY = height
    let maxX = -1
    let maxY = -1

    indices.forEach((index) => {
      const x = index % width
      const y = Math.floor(index / width)
      for (const [px, py] of [
        [x, y],
        [x - 1, y],
        [x, y - 1],
      ]) {
        if (px < 0 || py < 0 || px >= width || py >= height) continue
        this.writePixel(py * width + px)
        if (px < minX) minX = px
        if (py < minY) minY = py
        if (px > maxX) maxX = px
        if (py > maxY) maxY = py
      }
    })

    if (maxX < minX) return false
    this.context.putImageData(this.image, 0, 0, minX, minY, maxX - minX + 1, maxY - minY + 1)
    return true
  }

  writePixel(index) {
    const { width, height, cells } = this.document
    const cell = cells[index]
    const terrain = cell?.terrain ?? 'land_flat_dry_farmland'
    const elevation = Number(cell?.elevation) || 0
    const offset = index * 4
    const data = this.data

    if (!isTerrainVisible(this.visibility, terrain)) {
      data[offset + 3] = 0
      return
    }

    const x = index % width
    const y = Math.floor(index / width)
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

    brightness = clamp(brightness + (grainOf(index, this.seed) - 0.5) * 0.07, 0.55, 1.4)

    const rgb = rgbOf(terrain)
    data[offset] = clamp(rgb.r * brightness, 0, 255)
    data[offset + 1] = clamp(rgb.g * brightness, 0, 255)
    data[offset + 2] = clamp(rgb.b * brightness, 0, 255)
    data[offset + 3] = 255
  }
}

/** 一次性生成整张地物纹理（用于导出等无需增量更新的场景） */
export function buildTerrainCanvas(mapDocument, visibility = {}) {
  const { width, height, cells } = mapDocument
  const total = width * height
  if (!Array.isArray(cells) || cells.length !== total) {
    throw new Error('地图栅格数据不完整，无法渲染')
  }
  return new TerrainPainter(mapDocument, visibility).canvas
}
