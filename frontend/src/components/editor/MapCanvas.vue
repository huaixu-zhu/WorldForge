<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import MapPreview from '@/components/common/MapPreview.vue'
import { editorStore } from '@/stores/editorStore'
import { ZOOM_MAX, ZOOM_MIN } from '@/constants/tools'
import { terrainColor, terrainLabel } from '@/constants/terrain'
import { clamp } from '@/utils/format'

const props = defineProps({
  hue: { type: Number, default: 250 },
})

const emit = defineEmits(['paint', 'place-marker', 'select-at', 'river-click'])

const state = editorStore.state
const tool = editorStore.currentTool

const stageRef = ref(null)
const mapRef = ref(null)
const hover = ref({ visible: false, x: 0, y: 0, size: 16 })
const stamps = ref([])
const timers = []
const stageSize = ref({ width: 0, height: 0 })
let resizeObserver = null

const fitSize = computed(() => {
  const ratio = Math.max(1, state.width) / Math.max(1, state.height)
  const availableWidth = Math.max(60, stageSize.value.width - 64)
  const availableHeight = Math.max(60, stageSize.value.height - 78)
  let width = availableWidth
  let height = width / ratio
  if (height > availableHeight) {
    height = availableHeight
    width = height * ratio
  }
  return { width, height }
})

const planeStyle = computed(() => {
  const scale = state.zoom / 100
  return {
    width: `${Math.round(fitSize.value.width * scale)}px`,
    height: `${Math.round(fitSize.value.height * scale)}px`,
  }
})

function updateStageSize() {
  const element = stageRef.value
  if (!element) return
  stageSize.value = { width: element.clientWidth, height: element.clientHeight }
}

const brushTools = ['brush', 'eraser', 'water', 'forest', 'mountain']
const cursorActive = computed(() => brushTools.includes(state.toolKey))
const cursorTone = computed(() =>
  state.toolKey === 'eraser' ? 'rgba(220, 228, 242, 0.9)' : terrainColor(state.activeTerrain),
)
const cursorHint = computed(() => {
  if (!cursorActive.value) return tool.value.label
  return state.toolKey === 'eraser' ? '橡皮擦' : terrainLabel(state.activeTerrain)
})

function getCellPoint(event) {
  if (!mapRef.value) return null
  const rect = mapRef.value.getBoundingClientRect()
  if (!rect.width || !rect.height) return null
  const ratioX = (event.clientX - rect.left) / rect.width
  const ratioY = (event.clientY - rect.top) / rect.height
  if (ratioX < 0 || ratioX > 1 || ratioY < 0 || ratioY > 1) return null
  return {
    rect,
    x: clamp(Math.floor(ratioX * state.width), 0, state.width - 1),
    y: clamp(Math.floor(ratioY * state.height), 0, state.height - 1),
  }
}

function hideCursor() {
  hover.value.visible = false
  editorStore.setCursor(null, null)
}

function onMouseMove(event) {
  const point = getCellPoint(event)
  const stageRect = stageRef.value?.getBoundingClientRect()
  if (!point || !stageRect) {
    hideCursor()
    return
  }

  editorStore.setCursor(point.x, point.y)
  const cellPx = point.rect.width / Math.max(1, state.width)
  hover.value = {
    visible: true,
    x: event.clientX - stageRect.left,
    y: event.clientY - stageRect.top,
    size: clamp(cellPx * state.brushSize, 10, 180),
  }
}

let stampId = 0

function spawnStamp(color) {
  const id = ++stampId
  stamps.value.push({
    id,
    x: hover.value.x,
    y: hover.value.y,
    size: hover.value.size,
    color,
  })
  timers.push(
    setTimeout(() => {
      stamps.value = stamps.value.filter((stamp) => stamp.id !== id)
    }, 480),
  )
}

function onCanvasClick(event) {
  const point = getCellPoint(event)
  if (!point) return
  const activeTool = tool.value

  if (activeTool.addMarker) {
    emit('place-marker', { x: point.x, y: point.y })
    spawnStamp('#5fd6a6')
    return
  }

  if (activeTool.brush) {
    emit('paint', { x: point.x, y: point.y, tool: activeTool.key })
    const color = activeTool.key === 'eraser' ? '#aeb8c9' : terrainColor(state.activeTerrain)
    spawnStamp(color)
    return
  }

  if (activeTool.key === 'river') {
    emit('river-click')
    return
  }

  emit('select-at', { x: point.x, y: point.y })
}

function changeZoom(delta) {
  editorStore.setZoom(clamp(state.zoom + delta, ZOOM_MIN, ZOOM_MAX))
}

function resetZoom() {
  editorStore.setZoom(100)
}

function onWheel(event) {
  event.preventDefault()
  changeZoom(event.deltaY > 0 ? -25 : 25)
}

onBeforeUnmount(() => {
  timers.forEach((timer) => clearTimeout(timer))
  resizeObserver?.disconnect()
  resizeObserver = null
})

onMounted(() => {
  updateStageSize()
  if (typeof ResizeObserver !== 'undefined' && stageRef.value) {
    resizeObserver = new ResizeObserver(updateStageSize)
    resizeObserver.observe(stageRef.value)
  }
})
</script>

<template>
  <section class="canvas-wrap">
    <div
      ref="stageRef"
      class="canvas-stage"
      :class="{ 'canvas-stage--painting': cursorActive || tool.addMarker }"
      @mousemove="onMouseMove"
      @mouseleave="hideCursor"
      @click="onCanvasClick"
      @wheel="onWheel"
    >
      <div class="canvas-plane" :style="planeStyle">
        <div ref="mapRef" class="canvas-map">
          <MapPreview
            :width="state.width"
            :height="state.height"
            :hue="props.hue"
            :grid="false"
            class="canvas-art"
          />
          <div v-if="state.gridVisible" class="canvas-grid" />
          <div class="canvas-vignette" />

          <span class="corner corner--tl" />
          <span class="corner corner--tr" />
          <span class="corner corner--bl" />
          <span class="corner corner--br" />

          <div class="canvas-badge">
            <span class="canvas-badge__dot" />
            <span class="canvas-badge__text">地图画布占位 · PixiJS 渲染将在下一阶段接入</span>
          </div>
        </div>
      </div>

      <div v-if="hover.visible && cursorActive" class="canvas-cursor" :style="{
        left: `${hover.x}px`,
        top: `${hover.y}px`,
        width: `${hover.size}px`,
        height: `${hover.size}px`,
        borderColor: cursorTone,
      }" />

      <span
        v-for="stamp in stamps"
        :key="stamp.id"
        class="canvas-stamp"
        :style="{
          left: `${stamp.x}px`,
          top: `${stamp.y}px`,
          width: `${stamp.size}px`,
          height: `${stamp.size}px`,
          background: stamp.color,
        }"
      />

      <div class="canvas-view-tag">
        <span class="canvas-view-tag__label">视图</span>
        <span class="wf-mono">{{ cursorHint }}</span>
      </div>

      <div class="canvas-controls">
        <el-tooltip content="放大" placement="left">
          <button type="button" class="canvas-btn" @click.stop="changeZoom(25)">
            <el-icon><ZoomIn /></el-icon>
          </button>
        </el-tooltip>
        <button type="button" class="canvas-btn canvas-btn--value wf-mono" title="重置为 100%" @click.stop="resetZoom">
          {{ state.zoom }}%
        </button>
        <el-tooltip content="缩小" placement="left">
          <button type="button" class="canvas-btn" @click.stop="changeZoom(-25)">
            <el-icon><ZoomOut /></el-icon>
          </button>
        </el-tooltip>
        <span class="canvas-controls__sep" />
        <el-tooltip content="显示 / 隐藏参考网格" placement="left">
          <button
            type="button"
            class="canvas-btn"
            :class="{ 'canvas-btn--active': state.gridVisible }"
            @click.stop="editorStore.toggleGrid()"
          >
            <el-icon><Grid /></el-icon>
          </button>
        </el-tooltip>
        <el-tooltip content="适配视图（100%）" placement="left">
          <button type="button" class="canvas-btn" @click.stop="resetZoom">
            <el-icon><FullScreen /></el-icon>
          </button>
        </el-tooltip>
      </div>

      <div class="canvas-footnote">
        <span class="canvas-footnote__item">
          <span class="canvas-footnote__key">原点</span>左上
        </span>
        <span class="canvas-footnote__item">
          <span class="canvas-footnote__key">索引</span>
          <span class="wf-mono">i = y × w + x</span>
        </span>
        <span class="canvas-footnote__item">
          <span class="canvas-footnote__key">参考网格</span>10 × 10
        </span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.canvas-wrap {
  position: relative;
  flex: 1;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  container-type: inline-size;
  background: #0b0e13;
}

.canvas-stage {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  padding: 34px 30px 40px;
  overflow: hidden;
  background-color: #0b0e13;
  background-image:
    radial-gradient(rgba(255, 255, 255, 0.055) 1px, transparent 1px),
    radial-gradient(900px 500px at 50% 0%, rgba(109, 92, 255, 0.09), transparent 70%);
  background-size: 22px 22px, 100% 100%;
}

.canvas-stage--painting {
  cursor: none;
}

.canvas-plane {
  position: relative;
  flex: none;
  transition: width 0.16s ease, height 0.16s ease;
}

.canvas-map {
  position: absolute;
  inset: 0;
  overflow: hidden;
  border: 1px solid #38445a;
  border-radius: 10px;
  box-shadow:
    0 30px 70px rgba(0, 0, 0, 0.55),
    0 0 0 1px rgba(0, 0, 0, 0.5),
    0 0 60px rgba(109, 92, 255, 0.08);
}

.canvas-art {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  border-radius: 0;
  aspect-ratio: auto !important;
}

.canvas-grid {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image:
    repeating-linear-gradient(to right, rgba(168, 186, 214, 0.13) 0 1px, transparent 1px 10%),
    repeating-linear-gradient(to bottom, rgba(168, 186, 214, 0.13) 0 1px, transparent 1px 10%);
  mix-blend-mode: screen;
  opacity: 0.75;
}

.canvas-vignette {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background:
    radial-gradient(120% 100% at 50% 50%, transparent 55%, rgba(4, 6, 9, 0.42) 100%);
}

.corner {
  position: absolute;
  width: 14px;
  height: 14px;
  border-color: rgba(196, 188, 255, 0.65);
  border-style: solid;
  border-width: 0;
  pointer-events: none;
}

.corner--tl {
  top: 8px;
  left: 8px;
  border-top-width: 1px;
  border-left-width: 1px;
}

.corner--tr {
  top: 8px;
  right: 8px;
  border-top-width: 1px;
  border-right-width: 1px;
}

.corner--bl {
  bottom: 8px;
  left: 8px;
  border-bottom-width: 1px;
  border-left-width: 1px;
}

.corner--br {
  right: 8px;
  bottom: 8px;
  border-right-width: 1px;
  border-bottom-width: 1px;
}

.canvas-badge {
  position: absolute;
  bottom: 14px;
  left: 50%;
  display: flex;
  gap: 7px;
  align-items: center;
  max-width: calc(100% - 32px);
  padding: 5px 12px;
  overflow: hidden;
  font-size: 10.5px;
  color: rgba(232, 236, 245, 0.72);
  white-space: nowrap;
  border: 1px solid rgba(150, 165, 190, 0.24);
  border-radius: 999px;
  background: rgba(10, 14, 20, 0.72);
  backdrop-filter: blur(8px);
  transform: translateX(-50%);
  pointer-events: none;
}

.canvas-badge__text {
  overflow: hidden;
  text-overflow: ellipsis;
}

.canvas-badge__dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--wf-accent-strong);
  box-shadow: 0 0 8px rgba(132, 116, 255, 0.8);
}

.canvas-cursor {
  position: absolute;
  z-index: 4;
  pointer-events: none;
  border: 1px solid;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.08);
  box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.35);
  transform: translate(-50%, -50%);
}

.canvas-stamp {
  position: absolute;
  z-index: 3;
  pointer-events: none;
  border-radius: 50%;
  opacity: 0.55;
  transform: translate(-50%, -50%);
  animation: stamp-fade 0.48s ease-out forwards;
}

@keyframes stamp-fade {
  from {
    opacity: 0.6;
    transform: translate(-50%, -50%) scale(1);
  }

  to {
    opacity: 0;
    transform: translate(-50%, -50%) scale(1.6);
  }
}

.canvas-view-tag {
  position: absolute;
  top: 12px;
  left: 14px;
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 4px 10px;
  font-size: 10.5px;
  color: var(--wf-text-2);
  border: 1px solid var(--wf-border);
  border-radius: 999px;
  background: rgba(14, 18, 24, 0.8);
  backdrop-filter: blur(8px);
  pointer-events: none;
}

.canvas-view-tag__label {
  font-size: 9.5px;
  letter-spacing: 0.1em;
  color: var(--wf-text-4);
}

.canvas-controls {
  position: absolute;
  top: 12px;
  right: 12px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 4px;
  border: 1px solid var(--wf-border);
  border-radius: 9px;
  background: rgba(16, 20, 27, 0.9);
  backdrop-filter: blur(10px);
  box-shadow: var(--wf-shadow-sm);
}

.canvas-btn {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  color: var(--wf-text-2);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  transition: all 0.15s ease;
}

.canvas-btn:hover {
  color: var(--wf-text);
  background: var(--wf-hover);
}

.canvas-btn--value {
  width: 36px;
  font-size: 9.5px;
  color: #c3bbff;
}

.canvas-btn--active {
  color: #d6d0ff;
  border-color: rgba(109, 92, 255, 0.4);
  background: var(--wf-accent-soft);
}

.canvas-controls__sep {
  height: 1px;
  margin: 2px 4px;
  background: var(--wf-border);
}

.canvas-footnote {
  position: absolute;
  right: 16px;
  bottom: 12px;
  display: flex;
  gap: 16px;
  font-size: 10px;
  color: var(--wf-text-4);
  pointer-events: none;
}

.canvas-footnote__item {
  display: flex;
  gap: 5px;
  align-items: center;
}

.canvas-footnote__key {
  color: var(--wf-text-3);
}

@container (max-width: 660px) {
  .canvas-footnote {
    display: none;
  }
}
</style>
