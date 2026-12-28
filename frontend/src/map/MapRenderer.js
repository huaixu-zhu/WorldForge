import { Application, CanvasSource, Container, Graphics, Sprite, Texture } from 'pixi.js'
import { MapViewport } from './MapViewport'
import { TerrainPainter } from './terrainTexture'
import {
  circleRing,
  closeRing,
  clampPoint,
  distanceToPolyline,
  pointInRing,
  rectRing,
  round4,
} from './geometry'

const ACCENT_COLOR = 0xa78bfa
const DEFAULT_REGION_COLOR = 0xe8c87a

function createTexture(canvas) {
  return new Texture({
    source: new CanvasSource({
      resource: canvas,
      scaleMode: 'nearest',
    }),
  })
}

function parseColor(value, fallback = DEFAULT_REGION_COLOR) {
  if (typeof value !== 'string') return fallback
  const match = value.trim().match(/^#?([0-9a-fA-F]{6})$/)
  if (!match) return fallback
  return Number.parseInt(match[1], 16)
}

const DEFAULT_TOOL_CONFIG = {
  brush: true,
  eraser: false,
  select: false,
  vector: false,
  vectorMode: 'rect',
  vectorFill: true,
  vectorColor: '#E8C87A',
  brushShape: 'round',
  brushSize: 3,
  terrainColor: '#D8D8A8',
}

/**
 * PixiJS 地图渲染器。
 * 负责画布渲染、视图操作、坐标换算与绘制交互，不读写 Vue 状态；
 * 绘制结果通过回调交给 Vue/Store，再由上层回传格子索引做局部纹理刷新。
 */
export class MapRenderer {
  constructor({
    host,
    mapDocument,
    features = [],
    layers = [],
    terrainVisibility,
    toolConfig,
    selectedFeatureId = null,
    onCursor,
    onZoom,
    onPaintStart,
    onPaintMove,
    onPaintEnd,
    onSelectFeature,
    onCreateVector,
  }) {
    this.host = host
    this.document = mapDocument
    this.features = features?.length ? features : mapDocument?.features ?? []
    this.layers = layers
    this.terrainVisibility = terrainVisibility ?? mapDocument?.terrain_visibility ?? {}
    this.toolConfig = { ...DEFAULT_TOOL_CONFIG, ...(toolConfig || {}) }
    this.selectedFeatureId = selectedFeatureId

    this.onCursor = onCursor
    this.onZoom = onZoom
    this.onPaintStart = onPaintStart
    this.onPaintMove = onPaintMove
    this.onPaintEnd = onPaintEnd
    this.onSelectFeature = onSelectFeature
    this.onCreateVector = onCreateVector

    this.app = null
    this.viewport = null
    this.world = null
    this.painter = null
    this.texture = null
    this.terrainSprite = null
    this.vectorGraphics = null
    this.riverGraphics = null
    this.markerLayer = null
    this.selectionGraphics = null
    this.draftGraphics = null
    this.gridGraphics = null
    this.highlightGraphics = null

    this.gridStep = 0
    this.hoverCell = null
    this.hoverPoint = null
    this.panning = false
    this.panMoved = false
    this.panStart = null
    this.painting = false
    this.lastPaintCell = null
    this.draft = null
    this.draftDragging = false
    this.pointerId = null
    this.cursorMode = 'crosshair'
    this.renderFrame = 0
    this.destroyed = false
    this.resizeObserver = null
    this.lastScale = -1

    this.handleWheel = this.handleWheel.bind(this)
    this.handlePointerDown = this.handlePointerDown.bind(this)
    this.handlePointerMove = this.handlePointerMove.bind(this)
    this.handlePointerUp = this.handlePointerUp.bind(this)
    this.handlePointerLeave = this.handlePointerLeave.bind(this)
    this.handleContextMenu = (event) => event.preventDefault()
    this.handleKeyDown = this.handleKeyDown.bind(this)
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
    this.buildVectorLayer()
    this.buildRivers()
    this.buildMarkers()
    this.buildSelection()
    this.buildDraft()
    this.buildHighlight()

    this.viewport.fit()
    this.applyCamera(true)
    this.applyLayers()
    this.bindEvents()
    this.applyCursor()

    this.emitZoom()
    this.onCursor?.({ inside: false, x: null, y: null })
    app.render()
  }

  /* ------------------------------ 构建图层 ------------------------------ */

  buildTerrain() {
    this.painter = new TerrainPainter(this.document, this.terrainVisibility)
    this.texture = createTexture(this.painter.canvas)
    this.terrainSprite = new Sprite(this.texture)
    this.terrainSprite.width = this.document.width
    this.terrainSprite.height = this.document.height
    this.world.addChildAt(this.terrainSprite, 0)
  }

  buildGrid() {
    this.gridGraphics = new Graphics()
    this.world.addChild(this.gridGraphics)
  }

  buildVectorLayer() {
    this.vectorGraphics = new Graphics()
    this.world.addChild(this.vectorGraphics)
  }

  buildRivers() {
    this.riverGraphics = new Graphics()
    this.world.addChild(this.riverGraphics)
  }

  buildMarkers() {
    this.markerLayer = new Container()
    this.world.addChild(this.markerLayer)
  }

  buildSelection() {
    this.selectionGraphics = new Graphics()
    this.world.addChild(this.selectionGraphics)
  }

  buildDraft() {
    this.draftGraphics = new Graphics()
    this.world.addChild(this.draftGraphics)
  }

  buildHighlight() {
    this.highlightGraphics = new Graphics()
    this.world.addChild(this.highlightGraphics)
  }

  /* ------------------------------ 外部同步接口 ------------------------------ */

  setFeatures(features) {
    this.features = features ?? []
    this.redrawFeatures()
  }

  setSelectedFeature(id) {
    this.selectedFeatureId = id
    this.redrawSelection()
    this.queueRender()
  }

  setToolConfig(config) {
    this.toolConfig = { ...this.toolConfig, ...(config || {}) }
    this.applyCursor()
    this.redrawHighlight()
    this.queueRender()
  }

  setLayers(layers) {
    this.layers = layers ?? []
    this.applyLayers()
  }

  setTerrainVisibility(visibility) {
    if (!this.painter) return
    this.terrainVisibility = visibility ?? {}
    this.painter.setVisibility(this.terrainVisibility)
    this.texture?.source?.update?.()
    this.applyLayers()
    this.queueRender()
  }

  /** 绘制/擦除后的局部纹理刷新 */
  patchTerrain(indices) {
    if (!this.painter) return
    if (this.painter.paint(indices)) {
      this.texture?.source?.update?.()
      this.queueRender()
    }
  }

  /** 撤销、AI 整图替换后的整张纹理重建 */
  refreshTerrain() {
    if (!this.painter) return
    this.painter.buildAll()
    this.texture?.source?.update?.()
    this.redrawFeatures()
    this.queueRender()
  }

  applyLayers() {
    if (!this.world) return
    const targets = {
      'layer-terrain': this.terrainSprite,
      'layer-water': this.riverGraphics,
      'layer-annotation': this.markerLayer,
      'layer-custom': this.vectorGraphics,
    }

    this.layers.forEach((layer) => {
      const object = targets[layer.id]
      if (!object) return
      object.visible = layer.visible !== false
      object.alpha = typeof layer.opacity === 'number' ? layer.opacity : 1
    })

    this.queueRender()
  }

  /* ------------------------------ 事件绑定 ------------------------------ */

  bindEvents() {
    const canvas = this.app.canvas
    canvas.addEventListener('wheel', this.handleWheel, { passive: false })
    canvas.addEventListener('pointerdown', this.handlePointerDown)
    canvas.addEventListener('pointermove', this.handlePointerMove)
    canvas.addEventListener('pointerup', this.handlePointerUp)
    canvas.addEventListener('pointercancel', this.handlePointerUp)
    canvas.addEventListener('pointerleave', this.handlePointerLeave)
    canvas.addEventListener('contextmenu', this.handleContextMenu)
    window.addEventListener('keydown', this.handleKeyDown)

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

  cellOf(local) {
    const cell = this.viewport.screenToCell(local.x, local.y)
    return {
      x: Math.floor(cell.x),
      y: Math.floor(cell.y),
      inside: cell.inside,
    }
  }

  mapPoint(local) {
    const cell = this.viewport.screenToCell(local.x, local.y)
    const [x, y] = clampPoint(cell.x, cell.y, this.document.width, this.document.height)
    return { x, y }
  }

  /* ------------------------------ 指针交互 ------------------------------ */

  handlePointerDown(event) {
    if (!this.app) return
    const local = this.localPoint(event)

    if (event.button === 1 || event.button === 2) {
      this.startPan(event, local)
      return
    }
    if (event.button !== 0) return

    if (this.toolConfig.vector) {
      this.vectorDown(event, local)
      return
    }
    if (this.toolConfig.select) {
      this.selectDown(event, local)
      return
    }
    if (this.toolConfig.brush || this.toolConfig.eraser) {
      this.paintDown(event, local)
      return
    }
    this.startPan(event, local)
  }

  startPan(event, local) {
    this.panning = true
    this.panMoved = false
    this.panStart = local
    this.pointerId = event.pointerId
    this.app.canvas.style.cursor = 'grabbing'
    this.app.canvas.setPointerCapture?.(event.pointerId)
    event.preventDefault()
  }

  paintDown(event, local) {
    const cell = this.cellOf(local)
    if (!cell.inside) return
    this.painting = true
    this.pointerId = event.pointerId
    this.lastPaintCell = { x: cell.x, y: cell.y }
    this.onPaintStart?.()
    this.onPaintMove?.({ x: cell.x, y: cell.y, fromX: cell.x, fromY: cell.y })
    this.app.canvas.setPointerCapture?.(event.pointerId)
    event.preventDefault()
  }

  selectDown(event, local) {
    const cell = this.viewport.screenToCell(local.x, local.y)
    const feature = cell.inside ? this.featureAt(cell.x, cell.y) : null
    if (feature) {
      this.onSelectFeature?.(feature.id)
      return
    }
    this.startPan(event, local)
  }

  handlePointerMove(event) {
    if (!this.app) return
    const local = this.localPoint(event)

    if (this.panning) {
      const dx = local.x - this.panStart.x
      const dy = local.y - this.panStart.y
      if (Math.abs(dx) > 2 || Math.abs(dy) > 2) {
        this.panMoved = true
      }
      this.viewport.panBy(dx, dy)
      this.panStart = local
      this.applyCamera()
      this.emitCellAt(local)
      return
    }

    if (this.painting) {
      const cell = this.cellOf(local)
      if (cell.inside) {
        if (
          !this.lastPaintCell ||
          cell.x !== this.lastPaintCell.x ||
          cell.y !== this.lastPaintCell.y
        ) {
          this.onPaintMove?.({
            x: cell.x,
            y: cell.y,
            fromX: this.lastPaintCell?.x ?? cell.x,
            fromY: this.lastPaintCell?.y ?? cell.y,
          })
          this.lastPaintCell = { x: cell.x, y: cell.y }
        }
      }
      return
    }

    if (this.draft && this.draftDragging) {
      this.updateDragDraft(local)
      return
    }

    this.emitCellAt(local)
  }

  handlePointerUp(event) {
    const local = this.localPoint(event)

    if (this.painting) {
      this.painting = false
      this.lastPaintCell = null
      this.releasePointer(event)
      this.onPaintEnd?.()
      this.emitCellAt(local)
      return
    }

    if (this.panning) {
      const wasClick = !this.panMoved
      this.panning = false
      this.releasePointer(event)
      this.applyCursor()
      if (wasClick && this.toolConfig.select) {
        this.onSelectFeature?.(null)
      }
      return
    }

    if (this.draft && this.draftDragging) {
      this.finishDraft()
      this.releasePointer(event)
    }
  }

  handlePointerLeave() {
    if (this.panning || this.painting || this.draftDragging) return
    this.hoverCell = null
    this.hoverPoint = null
    this.redrawHighlight()
    this.redrawDraft()
    this.onCursor?.({ inside: false, x: null, y: null })
    this.queueRender()
  }

  releasePointer(event) {
    this.app?.canvas.releasePointerCapture?.(event.pointerId ?? this.pointerId)
    this.pointerId = null
  }

  applyCursor() {
    if (!this.app) return
    if (this.toolConfig.vector || this.toolConfig.brush || this.toolConfig.eraser) {
      this.cursorMode = 'crosshair'
    } else if (this.toolConfig.select) {
      this.cursorMode = 'default'
    } else {
      this.cursorMode = 'grab'
    }
    if (!this.panning) {
      this.app.canvas.style.cursor = this.cursorMode
    }
  }

  handleKeyDown(event) {
    if (event.key === 'Escape' && this.draft) {
      this.cancelDraft()
      return
    }
    if (event.key === 'Enter' && this.draft?.mode === 'polygon') {
      this.finishDraft()
    }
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

  /* ------------------------------ 矢量绘制 ------------------------------ */

  vectorDown(event, local) {
    const config = this.toolConfig
    if (config.vectorMode === 'polygon') {
      const point = this.mapPoint(local)
      if (!this.draft) {
        this.draft = { mode: 'polygon', points: [[point.x, point.y]] }
      } else {
        const first = this.draft.points[0]
        const firstScreen = this.viewport.cellToScreen(first[0], first[1])
        const nearFirst = Math.hypot(firstScreen.x - local.x, firstScreen.y - local.y) <= 10
        if (this.draft.points.length >= 3 && nearFirst) {
          this.finishDraft()
          return
        }
        this.draft.points.push([point.x, point.y])
      }
      this.hoverPoint = point
      this.redrawDraft()
      this.queueRender()
      return
    }

    const point = this.mapPoint(local)
    this.draft = {
      mode: config.vectorMode,
      start: point,
      current: point,
      points: config.vectorMode === 'freehand' ? [[point.x, point.y]] : [],
    }
    this.draftDragging = true
    this.pointerId = event.pointerId
    this.app.canvas.setPointerCapture?.(event.pointerId)
    this.redrawDraft()
    this.queueRender()
    event.preventDefault()
  }

  updateDragDraft(local) {
    const point = this.mapPoint(local)
    this.hoverPoint = point
    if (!this.draft) return
    this.draft.current = point
    if (this.draft.mode === 'freehand') {
      const last = this.draft.points[this.draft.points.length - 1]
      if (Math.hypot(point.x - last[0], point.y - last[1]) >= 0.4) {
        this.draft.points.push([point.x, point.y])
      }
    }
    this.redrawDraft()
    this.queueRender()
  }

  draftRing() {
    const draft = this.draft
    if (!draft) return []
    if (draft.mode === 'rect') {
      return rectRing(draft.start, draft.current)
    }
    if (draft.mode === 'circle') {
      const radius = Math.hypot(
        draft.current.x - draft.start.x,
        draft.current.y - draft.start.y,
      )
      return radius >= 0.4 ? circleRing(draft.start, radius) : []
    }
    if (draft.mode === 'freehand') {
      return draft.points.length >= 3 ? closeRing(draft.points) : []
    }
    return []
  }

  finishDraft() {
    const draft = this.draft
    if (!draft) return
    let coordinates = null

    if (draft.mode === 'polygon') {
      if (draft.points.length >= 3) coordinates = closeRing(draft.points)
    } else {
      coordinates = this.draftRing()
      if (draft.mode === 'rect') {
        const width = Math.abs(draft.current.x - draft.start.x)
        const height = Math.abs(draft.current.y - draft.start.y)
        if (width < 0.4 || height < 0.4) coordinates = null
      } else if (draft.mode === 'circle') {
        const radius = Math.hypot(
          draft.current.x - draft.start.x,
          draft.current.y - draft.start.y,
        )
        if (radius < 0.4) coordinates = null
      }
    }

    const mode = draft.mode
    this.draft = null
    this.draftDragging = false
    this.hoverPoint = null
    this.redrawDraft()
    this.queueRender()

    if (coordinates && coordinates.length >= 4) {
      this.onCreateVector?.({
        mode,
        coordinates: coordinates.map(([x, y]) => [round4(x), round4(y)]),
      })
    }
  }

  cancelDraft() {
    this.draft = null
    this.draftDragging = false
    this.hoverPoint = null
    this.redrawDraft()
    this.queueRender()
  }

  redrawDraft() {
    if (!this.draftGraphics) return
    this.draftGraphics.clear()
    if (!this.draft) return

    const scale = this.viewport.scale
    const color = parseColor(this.toolConfig.vectorColor)
    const fillAlpha = this.toolConfig.vectorFill ? 0.22 : 0
    const lineWidth = Math.max(0.8, 1.6 / scale)

    if (this.draft.mode === 'polygon') {
      const points = [...this.draft.points]
      const hover = this.hoverPoint
      const flat = points.flat()
      if (points.length >= 2) {
        this.draftGraphics.poly(flat, false)
        if (hover) {
          this.draftGraphics.lineTo(hover.x, hover.y)
        }
        this.draftGraphics.stroke({ width: lineWidth, color, alpha: 0.95 })
      }
      const size = Math.max(2.5, 7 / scale)
      points.forEach(([x, y]) => {
        this.draftGraphics.circle(x, y, size).fill({ color: 0x141020, alpha: 0.9 }).stroke({
          width: 1 / scale,
          color,
        })
      })
      return
    }

    const ring = this.draftRing()
    if (ring.length >= 4) {
      this.draftGraphics.poly(ring.flat())
      if (fillAlpha > 0) {
        this.draftGraphics.fill({ color, alpha: fillAlpha })
      }
      this.draftGraphics.stroke({ width: lineWidth, color, alpha: 0.95 })
      return
    }

    if (this.draft.mode === 'freehand' && this.draft.points.length >= 2) {
      const [first, ...rest] = this.draft.points
      this.draftGraphics.moveTo(first[0], first[1])
      rest.forEach(([x, y]) => this.draftGraphics.lineTo(x, y))
      this.draftGraphics.stroke({ width: lineWidth, color, alpha: 0.95 })
    }
  }

  /* ------------------------------ 要素渲染 ------------------------------ */

  featureVisible(feature) {
    const layer = this.layers.find((item) => item.id === feature.layer_id)
    return !layer || layer.visible !== false
  }

  featureAt(x, y) {
    if (!this.viewport) return null
    const tolerance = Math.max(1.2, 6 / this.viewport.scale)
    const features = this.features ?? []

    for (let index = features.length - 1; index >= 0; index -= 1) {
      const feature = features[index]
      if (!this.featureVisible(feature)) continue
      const geometry = feature.geometry ?? {}
      const coordinates = geometry.coordinates ?? []

      if (feature.type === 'region' && geometry.type === 'Polygon') {
        const ring = coordinates[0]
        if (!ring || ring.length < 3) continue
        if (pointInRing(x, y, ring)) return feature
        if (distanceToPolyline(x, y, ring) <= tolerance) return feature
        continue
      }

      if (geometry.type === 'LineString') {
        if (coordinates.length < 2) continue
        const points =
          feature.type === 'river'
            ? coordinates.map(([px, py]) => [px + 0.5, py + 0.5])
            : coordinates
        if (distanceToPolyline(x, y, points) <= tolerance) return feature
        continue
      }

      if (geometry.type === 'Point') {
        const point = coordinates[0]
        if (!point) continue
        const distance = Math.hypot(x - (point[0] + 0.5), y - (point[1] + 0.5))
        if (distance <= tolerance * 1.8) return feature
      }
    }
    return null
  }

  redrawFeatures() {
    if (!this.vectorGraphics || !this.riverGraphics || !this.markerLayer) return
    const scale = this.viewport.scale
    const features = this.features ?? []

    this.vectorGraphics.clear()
    this.riverGraphics.clear()
    const riverWidth = Math.max(0.6, 1.5 / scale)
    const regionLineWidth = Math.max(0.5, 1.3 / scale)

    features.forEach((feature) => {
      if (!this.featureVisible(feature)) return
      const geometry = feature.geometry ?? {}
      const properties = feature.properties ?? {}

      if (feature.type === 'region') {
        if (geometry.type === 'Polygon') {
          const ring = geometry.coordinates?.[0]
          if (!ring || ring.length < 3) return
          const color = parseColor(properties.color)
          const solid = properties.fill === 'solid'
          this.vectorGraphics.poly(ring.flat())
          if (solid) {
            this.vectorGraphics.fill({ color, alpha: 0.32 })
          }
          this.vectorGraphics.stroke({
            width: regionLineWidth,
            color,
            alpha: 0.95,
            join: 'round',
          })
          return
        }
        if (geometry.type === 'LineString') {
          const coordinates = geometry.coordinates ?? []
          if (coordinates.length < 2) return
          const color = parseColor(properties.color)
          this.drawPolyline(coordinates, color, regionLineWidth)
        }
        return
      }

      if (feature.type === 'river') {
        const coordinates = geometry.coordinates ?? []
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
      }
    })

    this.markerLayer.removeChildren().forEach((child) => child.destroy())
    const radius = Math.max(1.4, 4.2 / scale)
    features.forEach((feature) => {
      if (feature.type !== 'marker' || !this.featureVisible(feature)) return
      const point = feature.geometry?.coordinates?.[0]
      if (!point) return
      const marker = new Graphics()
      marker.circle(0, 0, radius + 1.4).fill({ color: 0x0b0e13, alpha: 0.65 })
      marker.circle(0, 0, radius).fill({ color: 0x7fe0b5 })
      marker.circle(0, 0, radius * 0.42).fill({ color: 0x0d2b24 })
      marker.position.set(point[0] + 0.5, point[1] + 0.5)
      this.markerLayer.addChild(marker)
    })

    this.redrawSelection()
  }

  drawPolyline(points, color, lineWidth) {
    this.vectorGraphics.moveTo(points[0][0], points[0][1])
    for (let index = 1; index < points.length; index += 1) {
      this.vectorGraphics.lineTo(points[index][0], points[index][1])
    }
    this.vectorGraphics.stroke({
      width: lineWidth,
      color,
      alpha: 0.95,
      cap: 'round',
      join: 'round',
    })
  }

  redrawSelection() {
    if (!this.selectionGraphics || !this.viewport) return
    this.selectionGraphics.clear()
    if (!this.selectedFeatureId) return

    const feature = (this.features ?? []).find((item) => item.id === this.selectedFeatureId)
    if (!feature || !this.featureVisible(feature)) return

    const scale = this.viewport.scale
    const geometry = feature.geometry ?? {}
    const lineWidth = Math.max(1, 2 / scale)

    if (feature.type === 'region' && geometry.type === 'Polygon') {
      const ring = geometry.coordinates?.[0]
      if (!ring || ring.length < 3) return
      this.selectionGraphics.poly(ring.flat())
      this.selectionGraphics.fill({ color: ACCENT_COLOR, alpha: 0.12 })
      this.selectionGraphics.stroke({ width: lineWidth, color: ACCENT_COLOR, alpha: 0.95 })

      const size = Math.max(2, 5 / scale)
      ring.slice(0, -1).forEach(([x, y]) => {
        this.selectionGraphics
          .rect(x - size / 2, y - size / 2, size, size)
          .fill({ color: 0x17122a, alpha: 0.9 })
          .stroke({ width: 1 / scale, color: ACCENT_COLOR, alpha: 0.95 })
      })
      return
    }

    if (geometry.type === 'LineString') {
      const coordinates = geometry.coordinates ?? []
      if (coordinates.length < 2) return
      const offset = feature.type === 'river' ? 0.5 : 0
      this.selectionGraphics.moveTo(coordinates[0][0] + offset, coordinates[0][1] + offset)
      for (let index = 1; index < coordinates.length; index += 1) {
        this.selectionGraphics.lineTo(
          coordinates[index][0] + offset,
          coordinates[index][1] + offset,
        )
      }
      this.selectionGraphics.stroke({
        width: lineWidth * 1.4,
        color: ACCENT_COLOR,
        alpha: 0.95,
        cap: 'round',
        join: 'round',
      })
      return
    }

    const point = geometry.coordinates?.[0]
    if (point) {
      const radius = Math.max(3, 7 / scale)
      this.selectionGraphics
        .circle(point[0] + 0.5, point[1] + 0.5, radius)
        .stroke({ width: lineWidth, color: ACCENT_COLOR, alpha: 0.95 })
    }
  }

  /* ------------------------------ 网格与笔刷预览 ------------------------------ */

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
      this.redrawDraft()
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

  redrawHighlight() {
    if (!this.highlightGraphics || !this.viewport) return
    this.highlightGraphics.clear()
    if (!this.hoverCell) return

    const scale = this.viewport.scale
    const config = this.toolConfig
    const { x, y } = this.hoverCell

    if (config.brush || config.eraser) {
      const size = config.brushSize || 3
      const shape = config.eraser ? 'round' : config.brushShape
      const color = config.eraser ? 0xe9ecf4 : parseColor(config.terrainColor, 0xffffff)

      if (shape === 'line') {
        const thickness = Math.min(4, Math.max(1, Math.round(size / 4)))
        const length = Math.max(2, Math.round(size / 2))
        const half = Math.floor(length / 2)
        this.highlightGraphics
          .rect(x - half, y - (thickness - 1) / 2, half * 2 + 1, thickness)
          .stroke({ width: 1 / scale, color, alpha: 0.85 })
      } else if (shape === 'square') {
        const half = Math.floor(size / 2)
        this.highlightGraphics
          .rect(x - half, y - half, half * 2 + 1, half * 2 + 1)
          .stroke({ width: 1 / scale, color, alpha: 0.85 })
      } else {
        this.highlightGraphics
          .circle(x + 0.5, y + 0.5, Math.max(size / 2, 0.5))
          .stroke({ width: 1 / scale, color, alpha: 0.9 })
      }

      this.highlightGraphics
        .rect(x, y, 1, 1)
        .fill({ color: 0xffffff, alpha: 0.08 })
        .stroke({ width: 1 / scale, color, alpha: 0.55 })
      return
    }

    this.highlightGraphics
      .rect(x, y, 1, 1)
      .fill({ color: 0xffffff, alpha: 0.1 })
      .stroke({ width: 1 / scale, color: 0xe3ddff, alpha: 0.9 })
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
    if (next) {
      this.hoverPoint = { x: cell.x, y: cell.y }
    } else {
      this.hoverPoint = null
    }

    if (changed) {
      this.redrawHighlight()
      if (this.draft?.mode === 'polygon') {
        this.redrawDraft()
      }
      this.queueRender()
    }

    if (this.toolConfig.select && this.app) {
      const feature = next ? this.featureAt(cell.x, cell.y) : null
      if (!this.panning) {
        this.app.canvas.style.cursor = feature ? 'pointer' : this.cursorMode
      }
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
    if (this.app && !this.panning) {
      this.app.canvas.style.cursor = mode
    }
  }

  destroy() {
    this.destroyed = true
    if (this.renderFrame) {
      cancelAnimationFrame(this.renderFrame)
      this.renderFrame = 0
    }
    this.resizeObserver?.disconnect()
    this.resizeObserver = null

    window.removeEventListener('keydown', this.handleKeyDown)

    const canvas = this.app?.canvas
    if (canvas) {
      canvas.removeEventListener('wheel', this.handleWheel)
      canvas.removeEventListener('pointerdown', this.handlePointerDown)
      canvas.removeEventListener('pointermove', this.handlePointerMove)
      canvas.removeEventListener('pointerup', this.handlePointerUp)
      canvas.removeEventListener('pointercancel', this.handlePointerUp)
      canvas.removeEventListener('pointerleave', this.handlePointerLeave)
      canvas.removeEventListener('contextmenu', this.handleContextMenu)
    }

    if (this.app) {
      this.app.destroy(true, { children: true, texture: true, textureSource: true })
      this.app = null
    }

    this.world = null
    this.painter = null
    this.texture = null
    this.terrainSprite = null
    this.vectorGraphics = null
    this.riverGraphics = null
    this.markerLayer = null
    this.selectionGraphics = null
    this.draftGraphics = null
    this.gridGraphics = null
    this.highlightGraphics = null
  }
}
