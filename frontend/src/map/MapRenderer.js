import { Application, CanvasSource, Container, Graphics, Sprite, Texture } from 'pixi.js'
import { MapViewport } from './MapViewport'
import { buildTerrainCanvas } from './terrainTexture'

function createTexture(canvas) {
  return new Texture({
    source: new CanvasSource({
      resource: canvas,
      scaleMode: 'nearest',
    }),
  })
}

/**
 * PixiJS 地图渲染器。
 * 仅负责画布渲染、视图操作与坐标换算，不读写 Vue 状态。
 * 通过回调把鼠标坐标与缩放比例交给 Vue 层。
 */
export class MapRenderer {
  constructor({ host, mapDocument, layers = [], terrainVisibility, onCursor, onZoom }) {
    this.host = host
    this.document = mapDocument
    this.layers = layers
    this.terrainVisibility =
      terrainVisibility ?? mapDocument?.terrain_visibility ?? {}
    this.onCursor = onCursor
    this.onZoom = onZoom

    this.app = null
    this.viewport = null
    this.world = null
    this.terrainSprite = null
    this.riverGraphics = null
    this.markerLayer = null
    this.gridGraphics = null
    this.highlightGraphics = null

    this.gridStep = 0
    this.hoverCell = null
    this.dragging = false
    this.dragPointerId = null
    this.lastPointer = { x: 0, y: 0 }
    this.cursorMode = 'grab'
    this.renderFrame = 0
    this.destroyed = false
    this.resizeObserver = null
    this.lastScale = -1

    this.handleWheel = this.handleWheel.bind(this)
    this.handlePointerDown = this.handlePointerDown.bind(this)
    this.handlePointerMove = this.handlePointerMove.bind(this)
    this.handlePointerUp = this.handlePointerUp.bind(this)
    this.handlePointerLeave = this.handlePointerLeave.bind(this)
  }

  async init() {
    const width = Math.max(1, this.host.clientWidth)
    const height = Math.max(1, this.host.clientHeight)

    const app = new Application()
    await app.init({
      width,
      height,
      background: '#0b0e13',
      antialias: false,
      autoStart: false,
      autoDensity: true,
      resolution: Math.min(window.devicePixelRatio || 1, 2),
      preference: 'webgl',
    })

    if (this.destroyed) {
      app.destroy(true, { children: true })
      return
    }

    this.app = app
    app.canvas.classList.add('map-canvas')
    this.host.appendChild(app.canvas)

    this.viewport = new MapViewport({
      width: this.document.width,
      height: this.document.height,
      padding: 26,
    })
    this.viewport.setViewSize(width, height)

    this.world = new Container()
    app.stage.addChild(this.world)

    this.buildTerrain()
    this.buildGrid()
    this.buildFeatures()
    this.buildHighlight()

    this.viewport.fit()
    this.applyCamera(true)
    this.applyLayers()
    this.bindEvents()

    this.emitZoom()
    this.onCursor?.({ inside: false, x: null, y: null })
    app.render()
  }

  buildTerrain() {
    const canvas = buildTerrainCanvas(this.document, this.terrainVisibility)
    const { width, height } = this.document

    this.baseTexture = createTexture(canvas)
    this.terrainSprite = new Sprite(this.baseTexture)
    this.terrainSprite.width = width
    this.terrainSprite.height = height
    this.world.addChildAt(this.terrainSprite, 0)
  }

  /** 三级地物显隐变化时重建地物纹理（隐藏格为透明） */
  setTerrainVisibility(visibility) {
    if (!this.world) return
    this.terrainVisibility = visibility ?? {}
    if (this.terrainSprite) {
      this.world.removeChild(this.terrainSprite)
      this.terrainSprite.destroy()
      this.terrainSprite = null
    }
    if (this.baseTexture) {
      this.baseTexture.destroy(true)
      this.baseTexture = null
    }
    this.buildTerrain()
    this.applyLayers()
    this.queueRender()
  }

  buildGrid() {
    this.gridGraphics = new Graphics()
    this.world.addChild(this.gridGraphics)
  }

  buildFeatures() {
    this.riverGraphics = new Graphics()
    this.world.addChild(this.riverGraphics)

    this.markerLayer = new Container()
    this.world.addChild(this.markerLayer)
  }

  buildHighlight() {
    this.highlightGraphics = new Graphics()
    this.world.addChild(this.highlightGraphics)
  }

  bindEvents() {
    const canvas = this.app.canvas
    canvas.addEventListener('wheel', this.handleWheel, { passive: false })
    canvas.addEventListener('pointerdown', this.handlePointerDown)
    canvas.addEventListener('pointermove', this.handlePointerMove)
    canvas.addEventListener('pointerup', this.handlePointerUp)
    canvas.addEventListener('pointercancel', this.handlePointerUp)
    canvas.addEventListener('pointerleave', this.handlePointerLeave)
    canvas.style.cursor = this.cursorMode

    if (typeof ResizeObserver !== 'undefined') {
      this.resizeObserver = new ResizeObserver(() => this.handleResize())
      this.resizeObserver.observe(this.host)
    }
  }

  localPoint(event) {
    const rect = this.app.canvas.getBoundingClientRect()
    return {
      x: event.clientX - rect.left,
      y: event.clientY - rect.top,
    }
  }

  handleWheel(event) {
    event.preventDefault()
    if (!this.app) return

    const local = this.localPoint(event)
    const factor = Math.exp(-event.deltaY * 0.0015)
    this.viewport.zoomTo(this.viewport.zoomPercent * factor, local.x, local.y)
    this.applyCamera()
    this.emitZoom()
    this.emitCellAt(local)
  }

  handlePointerDown(event) {
    if (event.button !== 0 && event.button !== 1) return
    const local = this.localPoint(event)
    this.dragging = true
    this.dragPointerId = event.pointerId
    this.lastPointer = local
    this.app.canvas.style.cursor = 'grabbing'
    this.app.canvas.setPointerCapture?.(event.pointerId)
    event.preventDefault()
  }

  handlePointerMove(event) {
    if (!this.app) return
    const local = this.localPoint(event)

    if (this.dragging) {
      const dx = local.x - this.lastPointer.x
      const dy = local.y - this.lastPointer.y
      this.lastPointer = local
      if (dx !== 0 || dy !== 0) {
        this.viewport.panBy(dx, dy)
        this.applyCamera()
      }
    }

    this.emitCellAt(local)
  }

  handlePointerUp(event) {
    if (!this.dragging) return
    this.dragging = false
    this.app?.canvas.releasePointerCapture?.(event.pointerId ?? this.dragPointerId)
    this.dragPointerId = null
    if (this.app) this.app.canvas.style.cursor = this.cursorMode
    this.emitCellAt(this.localPoint(event))
  }

  handlePointerLeave() {
    if (this.dragging) return
    this.hoverCell = null
    this.redrawHighlight()
    this.onCursor?.({ inside: false, x: null, y: null })
    this.queueRender()
  }

  handleResize() {
    if (!this.app || this.destroyed) return
    const width = Math.max(1, this.host.clientWidth)
    const height = Math.max(1, this.host.clientHeight)

    if (
      Math.abs(width - this.viewport.viewWidth) < 1 &&
      Math.abs(height - this.viewport.viewHeight) < 1
    ) {
      return
    }

    this.app.renderer.resize(width, height)
    this.viewport.resize(width, height)
    this.gridStep = 0
    this.lastScale = -1
    this.applyCamera(true)
    this.emitZoom()
  }

  applyCamera(force = false) {
    if (!this.world || !this.viewport) return

    const { offsetX, offsetY, scale } = this.viewport
    this.world.position.set(offsetX, offsetY)
    this.world.scale.set(scale)

    this.redrawGrid()
    if (force || Math.abs(scale - this.lastScale) > 0.0001) {
      this.lastScale = scale
      this.redrawFeatures()
      this.redrawHighlight()
    }
    this.queueRender()
  }

  redrawGrid() {
    if (!this.gridGraphics) return
    const scale = this.viewport.scale

    let step = 1
    while (scale * step < 26) step *= 2
    if (step === this.gridStep) return

    this.gridStep = step
    const { width, height } = this.document
    this.gridGraphics.clear()

    for (let x = step; x < width; x += step) {
      this.gridGraphics.moveTo(x, 0).lineTo(x, height)
    }
    for (let y = step; y < height; y += step) {
      this.gridGraphics.moveTo(0, y).lineTo(width, y)
    }
    this.gridGraphics.stroke({ width: 1 / scale, color: 0xa9bbd6, alpha: 0.1 })

    this.gridGraphics
      .rect(0, 0, width, height)
      .stroke({ width: 1.5 / scale, color: 0x93a7c7, alpha: 0.28 })
  }

  redrawFeatures() {
    if (!this.riverGraphics || !this.markerLayer) return
    const scale = this.viewport.scale
    const features = this.document.features ?? []

    this.riverGraphics.clear()
    const riverWidth = Math.max(0.5, 1.5 / scale)

    features.forEach((feature) => {
      if (feature.type !== 'river') return
      const coordinates = feature.geometry?.coordinates ?? []
      if (coordinates.length < 2) return

      this.riverGraphics.moveTo(coordinates[0][0] + 0.5, coordinates[0][1] + 0.5)
      for (let index = 1; index < coordinates.length; index += 1) {
        this.riverGraphics.lineTo(coordinates[index][0] + 0.5, coordinates[index][1] + 0.5)
      }
      this.riverGraphics.stroke({
        width: riverWidth,
        color: 0x9ad4f2,
        alpha: 0.9,
        cap: 'round',
        join: 'round',
      })
    })

    this.markerLayer.removeChildren().forEach((child) => child.destroy())
    const radius = Math.max(1.4, 4.2 / scale)
    features.forEach((feature) => {
      if (feature.type !== 'marker') return
      const point = feature.geometry?.coordinates?.[0]
      if (!point) return
      const marker = new Graphics()
      marker.circle(0, 0, radius + 1.4).fill({ color: 0x0b0e13, alpha: 0.65 })
      marker.circle(0, 0, radius).fill({ color: 0x7fe0b5 })
      marker.circle(0, 0, radius * 0.42).fill({ color: 0x0d2b24 })
      marker.position.set(point[0] + 0.5, point[1] + 0.5)
      this.markerLayer.addChild(marker)
    })
  }

  redrawHighlight() {
    if (!this.highlightGraphics || !this.viewport) return
    this.highlightGraphics.clear()
    if (!this.hoverCell) return

    const { x, y } = this.hoverCell
    const lineWidth = 1 / this.viewport.scale
    this.highlightGraphics
      .rect(x, y, 1, 1)
      .fill({ color: 0xffffff, alpha: 0.1 })
      .stroke({ width: lineWidth, color: 0xe3ddff, alpha: 0.9 })
  }

  emitCellAt(local) {
    const cell = this.viewport.screenToCell(local.x, local.y)
    const next = cell.inside
      ? { x: Math.floor(cell.x), y: Math.floor(cell.y) }
      : null

    const changed =
      (!next && this.hoverCell) ||
      (next && this.hoverCell && (next.x !== this.hoverCell.x || next.y !== this.hoverCell.y)) ||
      (next && !this.hoverCell)

    this.hoverCell = next
    if (changed) {
      this.redrawHighlight()
      this.queueRender()
    }
    this.onCursor?.(next ? { inside: true, ...next } : { inside: false, x: null, y: null })
  }

  emitZoom() {
    this.onZoom?.(Math.round(this.viewport.zoomPercent))
  }

  queueRender() {
    if (this.renderFrame || this.destroyed) return
    this.renderFrame = requestAnimationFrame(() => {
      this.renderFrame = 0
      if (!this.destroyed) this.app?.render()
    })
  }

  zoomBy(factor) {
    if (!this.viewport) return
    this.viewport.zoomTo(this.viewport.zoomPercent * factor)
    this.applyCamera()
    this.emitZoom()
  }

  setZoomPercent(percent) {
    if (!this.viewport) return
    this.viewport.zoomTo(percent)
    this.applyCamera()
    this.emitZoom()
  }

  fit() {
    if (!this.viewport) return
    this.viewport.fit()
    this.gridStep = 0
    this.lastScale = -1
    this.applyCamera(true)
    this.emitZoom()
  }

  setGridVisible(visible) {
    if (!this.gridGraphics) return
    this.gridGraphics.visible = Boolean(visible)
    this.queueRender()
  }

  setCursorMode(mode) {
    this.cursorMode = mode
    if (this.app && !this.dragging) {
      this.app.canvas.style.cursor = mode
    }
  }

  setLayers(layers) {
    this.layers = layers
    this.applyLayers()
  }

  applyLayers() {
    if (!this.world) return
    const targets = {
      'layer-terrain': this.terrainSprite,
      'layer-water': this.riverGraphics,
      'layer-annotation': this.markerLayer,
    }

    this.layers.forEach((layer) => {
      const object = targets[layer.id]
      if (!object) return
      object.visible = layer.visible !== false
      object.alpha = typeof layer.opacity === 'number' ? layer.opacity : 1
    })

    this.queueRender()
  }

  destroy() {
    this.destroyed = true
    if (this.renderFrame) {
      cancelAnimationFrame(this.renderFrame)
      this.renderFrame = 0
    }
    this.resizeObserver?.disconnect()
    this.resizeObserver = null

    const canvas = this.app?.canvas
    if (canvas) {
      canvas.removeEventListener('wheel', this.handleWheel)
      canvas.removeEventListener('pointerdown', this.handlePointerDown)
      canvas.removeEventListener('pointermove', this.handlePointerMove)
      canvas.removeEventListener('pointerup', this.handlePointerUp)
      canvas.removeEventListener('pointercancel', this.handlePointerUp)
      canvas.removeEventListener('pointerleave', this.handlePointerLeave)
    }

    if (this.app) {
      this.app.destroy(true, { children: true, texture: true, textureSource: true })
      this.app = null
    }

    this.world = null
    this.terrainSprite = null
    this.riverGraphics = null
    this.markerLayer = null
    this.gridGraphics = null
    this.highlightGraphics = null
    this.baseTexture = null
  }
}
