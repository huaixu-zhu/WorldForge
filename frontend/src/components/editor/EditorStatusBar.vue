<script setup>
import { computed } from 'vue'
import { editorStore as store } from '@/stores/editorStore'
import { formatNumber, formatRelative } from '@/utils/format'

const state = store.state

const coordText = computed(() =>
  state.cursor.x === null || state.cursor.y === null
    ? '— , —'
    : `${state.cursor.x} , ${state.cursor.y}`,
)

const activeLayerName = computed(
  () => state.layers.find((layer) => layer.id === state.activeLayerId)?.name ?? '—',
)

const savedText = computed(() => {
  if (state.saving) return '正在保存…'
  if (state.dirty) return '有未保存的修改'
  return `已保存 · ${formatRelative(state.lastSavedAt)}`
})
</script>

<template>
  <footer class="status-bar">
    <div class="status-bar__group">
      <span class="status-bar__item status-bar__item--coord">
        <span class="status-bar__key">坐标</span>
        <span class="wf-mono">{{ coordText }}</span>
      </span>
      <i />
      <span class="status-bar__item">
        <span class="status-bar__key">缩放</span>
        <span class="wf-mono">{{ state.zoom }}%</span>
      </span>
      <i />
      <span class="status-bar__item">
        <span class="status-bar__key">地图尺寸</span>
        <span class="wf-mono">{{ state.width }} × {{ state.height }}</span>
      </span>
      <i />
      <span class="status-bar__item">
        <span class="status-bar__key">总格数</span>
        <span class="wf-mono">{{ formatNumber(state.width * state.height) }}</span>
      </span>
    </div>

    <div class="status-bar__group">
      <span class="status-bar__item">
        <span class="status-bar__key">工具</span>
        {{ store.currentTool.value.label }}
      </span>
      <i />
      <span class="status-bar__item">
        <span class="status-bar__key">图层</span>
        {{ activeLayerName }}
      </span>
      <i />
      <span class="status-bar__save" :class="`is-${store.statusTone.value}`">
        <span class="status-bar__indicator" />
        {{ savedText }}
      </span>
      <i />
      <span class="status-bar__item wf-mono">schema 1.0</span>
    </div>
  </footer>
</template>

<style scoped>
.status-bar {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  height: var(--wf-editor-status);
  padding: 0 12px;
  font-size: 10.5px;
  color: var(--wf-text-4);
  border-top: 1px solid var(--wf-border);
  background: #0f1319;
}

.status-bar__group {
  display: flex;
  gap: 10px;
  align-items: center;
  min-width: 0;
}

.status-bar__group i {
  width: 1px;
  height: 11px;
  background: var(--wf-border);
}

.status-bar__item {
  display: flex;
  gap: 5px;
  align-items: center;
  white-space: nowrap;
}

.status-bar__key {
  color: #4a5464;
}

.status-bar__item--coord {
  color: var(--wf-text-2);
}

.status-bar__save {
  display: flex;
  gap: 6px;
  align-items: center;
  white-space: nowrap;
}

.status-bar__indicator {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--wf-success);
}

.status-bar__save.is-dirty {
  color: #d9b168;
}

.status-bar__save.is-dirty .status-bar__indicator {
  background: var(--wf-warning);
}

.status-bar__save.is-saving {
  color: #96b2ff;
}

.status-bar__save.is-saving .status-bar__indicator {
  background: var(--wf-blue);
  animation: status-pulse 0.9s ease-in-out infinite;
}

@keyframes status-pulse {
  50% {
    opacity: 0.3;
  }
}
</style>
