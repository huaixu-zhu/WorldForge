<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { MapRenderer } from '@/map/MapRenderer'
import { editorStore } from '@/stores/editorStore'
import { brushShapeOf, terrainColor } from '@/constants/terrain'

const state = editorStore.state
const tool = editorStore.currentTool

const hostRef = ref(null)
const rendererRef = shallowRef(null)
const ready = ref(false)
const renderError = ref('')
let rendererToken = 0

const errorText = computed(() => state.docError || renderError.value)
const showLoading = computed(() => !state.document && !errorText.value)

function currentToolConfig() {
  const active = tool.value
  return {
    brush: Boolean(active.brush) && active.key !== 'eraser',
    eraser: active.key === 'eraser',
    select: active.key === 'select',
    vector: Boolean(active.vector),
    vectorMode: state.vectorMode,
    vectorFill: state.vectorFill,
    vectorColor: state.vectorColor,
    brushShape: active.key === 'eraser' ? 'round' : brushShapeOf(state.activeTerrain),
    brushSize: state.brushSize,
    terrainColor: terrainColor(state.activeTerrain),
  }
}

function syncLayers() {
  rendererRef.value?.setLayers(state.layers)
}

async function createRenderer() {
  if (!hostRef.value || !state.document) return

  const documentAtStart = state.document
  const token = ++rendererToken
  ready.value = false

  const renderer = new MapRenderer({
    host: hostRef.value,
    mapDocument: documentAtStart,
    features: state.features,
    layers: state.layers,
    terrainVisibility: state.terrainVisibility,
    toolConfig: currentToolConfig(),
    selectedFeatureId: state.selectedFeatureId,
    onCursor: ({ inside, x, y }) => {
      editorStore.setCursor(inside ? x : null, inside ? y : null)
    },
    onZoom: (percent) => {
      editorStore.setZoom(percent)
    },
    onPaintStart: () => {
      editorStore.beginStroke(state.toolKey === 'eraser' ? 'erase' : 'paint')
    },
    onPaintMove: ({ x, y, fromX, fromY }) => {
      const indices = editorStore.paintStroke(x, y, fromX, fromY)
      if (indices.length) rendererRef.value?.patchTerrain(indices)
    },
    onPaintEnd: () => {
      editorStore.endStroke()
    },
    onSelectFeature: (id) => {
      editorStore.selectFeature(id)
    },
    onCreateVector: (geometry) => {
      editorStore.addVectorFeature(geometry)
    },
  })

  try {
    await renderer.init()
    if (token !== rendererToken || state.document !== documentAtStart) {
      renderer.destroy()
      return
    }
    rendererRef.value = renderer
    renderer.setGridVisible(state.gridVisible)
    syncLayers()
    ready.value = true
  } catch (error) {
    console.error('[WorldForge] PixiJS 画布初始化失败', error)
    renderer.destroy()
    if (token === rendererToken) {
      renderError.value = `画布初始化失败：${error?.message || '浏览器可能不支持 WebGL'}`
    }
  }
}

function destroyRenderer() {
  rendererToken += 1
  if (!rendererRef.value) return
  rendererRef.value.destroy()
  rendererRef.value = null
  ready.value = false
}

function retry() {
  renderError.value = ''
  if (!state.document) {
    editorStore.loadDocument()
    return
  }
  createRenderer()
}

function zoomIn() {
  rendererRef.value?.zoomBy(1.25)
}

function zoomOut() {
  rendererRef.value?.zoomBy(0.8)
}

function fitView() {
  rendererRef.value?.fit()
}

watch(
  () => state.document,
  async (document) => {
    destroyRenderer()
    if (document) {
      await createRenderer()
    }
  },
)

watch(
  () => state.layers,
  () => syncLayers(),
  { deep: true },
)

watch(
  () => state.gridVisible,
  (visible) => rendererRef.value?.setGridVisible(visible),
)

watch(
  () => state.terrainVisibility,
  (visibility) => rendererRef.value?.setTerrainVisibility(visibility),
  { deep: true },
)

watch(
  () => state.features,
  (features) => rendererRef.value?.setFeatures(features),
  { deep: true },
)

watch(
  () => state.selectedFeatureId,
  (id) => rendererRef.value?.setSelectedFeature(id),
)

watch(
  () => state.revision,
  () => rendererRef.value?.refreshTerrain(),
)

watch(
  () => [
    state.toolKey,
    state.brushSize,
    state.activeTerrain,
    state.vectorMode,
    state.vectorFill,
    state.vectorColor,
  ],
  () => rendererRef.value?.setToolConfig(currentToolConfig()),
)

onMounted(() => {
  if (state.document) {
    createRenderer()
  } else if (!errorText.value && !state.docLoading) {
    editorStore.loadDocument()
  }
})

onBeforeUnmount(() => {
  destroyRenderer()
})
</script>

<template>
  <section class="canvas-wrap">
    <div ref="hostRef" class="canvas-host" />

    <div v-if="showLoading && !errorText" class="canvas-overlay">
      <span class="canvas-spinner" />
      <p>正在从后端加载地图数据…</p>
      <span class="canvas-overlay__hint">首次生成地图可能需要几秒</span>
    </div>

    <div v-if="errorText" class="canvas-overlay canvas-overlay--error">
      <span class="canvas-overlay__icon">
        <el-icon :size="22"><WarningFilled /></el-icon>
      </span>
      <p>地图数据加载失败</p>
      <span class="canvas-overlay__hint">{{ errorText }}</span>
      <span class="canvas-overlay__hint">请确认后端服务已启动（http://127.0.0.1:8000）</span>
      <el-button type="primary" size="small" @click="retry">重新加载</el-button>
    </div>

    <div class="canvas-view-tag">
      <span class="canvas-view-tag__label">视图</span>
      <span>{{ tool.label }}</span>
      <span class="canvas-view-tag__sep" />
      <span class="wf-mono">{{ state.zoom }}%</span>
    </div>

    <div class="canvas-controls">
      <el-tooltip content="放大" placement="left">
        <button type="button" class="canvas-btn" :disabled="!ready" @click.stop="zoomIn">
          <el-icon><ZoomIn /></el-icon>
        </button>
      </el-tooltip>
      <button
        type="button"
        class="canvas-btn canvas-btn--value wf-mono"
        :disabled="!ready"
        title="重置为适配视图"
        @click.stop="fitView"
      >
        {{ state.zoom }}%
      </button>
      <el-tooltip content="缩小" placement="left">
        <button type="button" class="canvas-btn" :disabled="!ready" @click.stop="zoomOut">
          <el-icon><ZoomOut /></el-icon>
        </button>
      </el-tooltip>
      <span class="canvas-controls__sep" />
      <el-tooltip content="显示 / 隐藏参考网格" placement="left">
        <button
          type="button"
          class="canvas-btn"
          :class="{ 'canvas-btn--active': state.gridVisible }"
          :disabled="!ready"
          @click.stop="editorStore.toggleGrid()"
        >
          <el-icon><Grid /></el-icon>
        </button>
      </el-tooltip>
      <el-tooltip content="地图居中（适配视图）" placement="left">
        <button type="button" class="canvas-btn" :disabled="!ready" @click.stop="fitView">
          <el-icon><FullScreen /></el-icon>
        </button>
      </el-tooltip>
    </div>

    <div class="canvas-footnote">
      <span class="canvas-footnote__item">
        <span class="canvas-footnote__key">原点</span>左上
      </span>
      <span class="canvas-footnote__item">
        <span class="canvas-footnote__key">平移</span>中键 / 右键拖动
      </span>
      <span class="canvas-footnote__item">
        <span class="canvas-footnote__key">渲染</span>PixiJS
      </span>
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

.canvas-host {
  position: absolute;
  inset: 0;
}

.canvas-host :deep(.map-canvas) {
  display: block;
  width: 100%;
  height: 100%;
  touch-action: none;
}

.canvas-overlay {
  position: absolute;
  inset: 0;
  z-index: 5;
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  justify-content: center;
  padding: 24px;
  text-align: center;
  background:
    radial-gradient(600px 320px at 50% 40%, rgba(109, 92, 255, 0.1), transparent 70%),
    rgba(11, 14, 19, 0.92);
  backdrop-filter: blur(2px);
}

.canvas-overlay p {
  font-size: 13px;
  font-weight: 500;
  color: var(--wf-text-2);
}

.canvas-overlay__hint {
  font-size: 11px;
  color: var(--wf-text-4);
}

.canvas-overlay__icon {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  margin-bottom: 2px;
  color: #e8b34a;
  border: 1px solid rgba(232, 179, 74, 0.32);
  border-radius: 12px;
  background: rgba(232, 179, 74, 0.1);
}

.canvas-overlay .el-button {
  margin-top: 8px;
}

.canvas-spinner {
  width: 26px;
  height: 26px;
  margin-bottom: 4px;
  border: 2px solid rgba(109, 92, 255, 0.22);
  border-top-color: var(--wf-accent);
  border-radius: 50%;
  animation: canvas-spin 0.85s linear infinite;
}

@keyframes canvas-spin {
  to {
    transform: rotate(360deg);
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
  background: rgba(14, 18, 24, 0.82);
  backdrop-filter: blur(8px);
  pointer-events: none;
}

.canvas-view-tag__label {
  font-size: 9.5px;
  letter-spacing: 0.1em;
  color: var(--wf-text-4);
}

.canvas-view-tag__sep {
  width: 1px;
  height: 10px;
  background: var(--wf-border-strong);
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

.canvas-btn:hover:not(:disabled) {
  color: var(--wf-text);
  background: var(--wf-hover);
}

.canvas-btn:disabled {
  color: var(--wf-text-4);
  cursor: not-allowed;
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
