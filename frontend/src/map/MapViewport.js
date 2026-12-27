import { ZOOM_MAX, ZOOM_MIN } from '@/constants/tools'
import { clamp } from '@/utils/format'

/**
 * 地图视口计算：只负责缩放、平移与坐标换算，不涉及渲染。
 * 约定：scale 表示「每个地图格对应的屏幕像素」，offset 表示地图左上角的屏幕位置。
 */
export class MapViewport {
  constructor({ width, height, padding = 24 }) {
    this.mapWidth = Math.max(1, width)
    this.mapHeight = Math.max(1, height)
    this.padding = padding

    this.viewWidth = 1
    this.viewHeight = 1
    this.scale = 1
    this.offsetX = 0
    this.offsetY = 0
  }

  setViewSize(width, height) {
    this.viewWidth = Math.max(1, width)
    this.viewHeight = Math.max(1, height)
  }

  /** 完整显示地图所需的缩放比例 */
  get fitScale() {
    const availableWidth = Math.max(1, this.viewWidth - this.padding * 2)
    const availableHeight = Math.max(1, this.viewHeight - this.padding * 2)
    return Math.min(availableWidth / this.mapWidth, availableHeight / this.mapHeight)
  }

  /** 100% 表示适配视图，而不是 1 格 = 1 像素 */
  get zoomPercent() {
    return (this.scale / this.fitScale) * 100
  }

  fit() {
    this.scale = this.fitScale
    this.center()
  }

  center() {
    this.offsetX = (this.viewWidth - this.mapWidth * this.scale) / 2
    this.offsetY = (this.viewHeight - this.mapHeight * this.scale) / 2
  }

  /** 以屏幕某点为锚点缩放到指定百分比 */
  zoomTo(percent, screenX = this.viewWidth / 2, screenY = this.viewHeight / 2) {
    const targetScale = (clamp(percent, ZOOM_MIN, ZOOM_MAX) / 100) * this.fitScale
    const anchor = this.screenToCell(screenX, screenY)
    this.scale = targetScale
    this.offsetX = screenX - anchor.x * targetScale
    this.offsetY = screenY - anchor.y * targetScale
    this.clampOffsets()
  }

  /** 画布尺寸变化时保持当前缩放百分比与视图中心 */
  resize(width, height) {
    const percent = this.zoomPercent
    const centerCell = this.screenToCell(this.viewWidth / 2, this.viewHeight / 2)

    this.setViewSize(width, height)

    if (Math.abs(percent - 100) < 0.5) {
      this.fit()
      return
    }

    this.scale = (clamp(percent, ZOOM_MIN, ZOOM_MAX) / 100) * this.fitScale
    this.offsetX = this.viewWidth / 2 - centerCell.x * this.scale
    this.offsetY = this.viewHeight / 2 - centerCell.y * this.scale
    this.clampOffsets()
  }

  panBy(dx, dy) {
    this.offsetX += dx
    this.offsetY += dy
    this.clampOffsets()
  }

  /** 避免把地图完全拖出可视区域 */
  clampOffsets() {
    const mapWidthPx = this.mapWidth * this.scale
    const mapHeightPx = this.mapHeight * this.scale
    const visible = Math.min(96, this.viewWidth * 0.5, this.viewHeight * 0.5)

    if (mapWidthPx <= this.viewWidth) {
      this.offsetX = (this.viewWidth - mapWidthPx) / 2
    } else {
      this.offsetX = clamp(this.offsetX, -(mapWidthPx - visible), this.viewWidth - visible)
    }

    if (mapHeightPx <= this.viewHeight) {
      this.offsetY = (this.viewHeight - mapHeightPx) / 2
    } else {
      this.offsetY = clamp(this.offsetY, -(mapHeightPx - visible), this.viewHeight - visible)
    }
  }

  /** 屏幕坐标 → 地图格坐标（返回小数，便于精确锚点缩放） */
  screenToCell(screenX, screenY) {
    const x = (screenX - this.offsetX) / this.scale
    const y = (screenY - this.offsetY) / this.scale
    return {
      x,
      y,
      inside: x >= 0 && y >= 0 && x < this.mapWidth && y < this.mapHeight,
    }
  }

  cellToScreen(cellX, cellY) {
    return {
      x: this.offsetX + cellX * this.scale,
      y: this.offsetY + cellY * this.scale,
    }
  }
}
