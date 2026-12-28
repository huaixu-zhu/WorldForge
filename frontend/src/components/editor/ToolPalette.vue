<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import ToolIcon from './ToolIcon.vue'
import { editorStore as store } from '@/stores/editorStore'
import { EDITOR_TOOLS } from '@/constants/tools'
import {
  DEFAULT_TERRAIN,
  TERRAIN_MAP,
  TERRAIN_TREE,
  terrainColor,
} from '@/constants/terrain'

const state = store.state
const tool = store.currentTool

const activeGroup = ref('land')

const showTerrainPalette = computed(() => Boolean(tool.value.brush) && tool.value.key !== 'eraser')
const markerCount = computed(() => state.features.filter((feature) => feature.type === 'marker').length)
const activeTerrain = computed(() => TERRAIN_MAP[state.activeTerrain] ?? TERRAIN_MAP[DEFAULT_TERRAIN])
const currentGroup = computed(
  () => TERRAIN_TREE.find((group) => group.id === activeGroup.value) ?? TERRAIN_TREE[0],
)

watch(
  () => state.activeTerrain,
  (value) => {
    const level1 = TERRAIN_MAP[value]?.level1
    if (level1) activeGroup.value = level1
  },
)

const brushSize = computed({
  get: () => state.brushSize,
  set: (value) => store.setBrushSize(value),
})

const brushPreviewStyle = computed(() => {
  const size = 10 + state.brushSize * 3.4
  const color = tool.value.key === 'eraser' ? '#8b95aa' : terrainColor(state.activeTerrain)
  return {
    width: `${size}px`,
    height: `${size}px`,
    background: tool.value.key === 'eraser' ? 'transparent' : color,
    borderColor: tool.value.key === 'eraser' ? 'rgba(233, 236, 244, 0.55)' : 'rgba(255, 255, 255, 0.75)',
  }
})

function handleTool(nextTool) {
  store.setTool(nextTool.key)
  if (nextTool.key === 'river') {
    ElMessage.info('河流绘制将在 P1 版本提供，当前可查看已有河流要素')
  }
}
</script>

<template>
  <aside class="tool-palette">
    <div class="tool-rail">
      <button
        v-for="item in EDITOR_TOOLS"
        :key="item.key"
        type="button"
        class="tool-btn"
        :class="{ 'tool-btn--active': state.toolKey === item.key }"
        @click="handleTool(item)"
      >
        <ToolIcon :name="item.key" :size="21" />
        <span class="tool-btn__label">{{ item.label }}</span>
        <kbd class="tool-btn__key">{{ item.shortcut }}</kbd>
      </button>
    </div>

    <div class="tool-panel">
      <div class="tool-panel__head">
        <span class="tool-panel__kicker">当前工具</span>
        <h3>
          {{ tool.label }}
          <kbd>{{ tool.shortcut }}</kbd>
        </h3>
        <p>{{ tool.hint }}</p>
      </div>

      <template v-if="showTerrainPalette">
        <div class="panel-block">
          <div class="panel-block__head">
            <span>地物分级</span>
            <em>{{ activeTerrain.label }}</em>
          </div>

          <div class="level1-tabs">
            <button
              v-for="group in TERRAIN_TREE"
              :key="group.id"
              type="button"
              class="level1-tab"
              :class="{ 'level1-tab--active': activeGroup === group.id }"
              @click="activeGroup = group.id"
            >
              {{ group.label }}
            </button>
          </div>

          <div v-for="level2 in currentGroup.children" :key="level2.id" class="terrain-group">
            <div class="terrain-group__label">{{ level2.label }}</div>
            <div class="terrain-grid">
              <button
                v-for="item in level2.children"
                :key="item.code"
                type="button"
                class="terrain-item"
                :class="{ 'terrain-item--active': state.activeTerrain === item.code }"
                :title="`${level2.label} · ${item.label}`"
                @click="store.setTerrain(item.code)"
              >
                <span class="terrain-item__swatch" :style="{ background: item.color }" />
                <span class="terrain-item__name">{{ item.label }}</span>
              </button>
            </div>
          </div>
        </div>
      </template>

      <div v-if="tool.brush" class="panel-block">
        <div class="panel-block__head">
          <span>笔刷大小</span>
          <em class="wf-mono">{{ state.brushSize }} 格</em>
        </div>
        <el-slider v-model="brushSize" :min="1" :max="16" :show-tooltip="false" />
        <div class="brush-preview">
          <span class="brush-preview__stage">
            <span class="brush-preview__dot" :style="brushPreviewStyle" />
          </span>
          <span class="brush-preview__text">
            {{
              tool.key === 'eraser'
                ? '擦除后恢复为旱作耕地'
                : `笔刷 ${state.brushSize} × ${state.brushSize} 格 · ${activeTerrain.label}`
            }}
          </span>
        </div>
      </div>

      <div v-else-if="tool.key === 'city'" class="panel-block">
        <div class="tip-card">
          <span class="tip-card__icon"><ToolIcon name="city" :size="16" /></span>
          <div>
            <strong>城市标记</strong>
            <p>演示地图中的城市标记已在画布上渲染，放置与编辑将在要素编辑阶段接入。</p>
          </div>
        </div>
        <div class="panel-row">
          <span>已有城市</span>
          <b class="wf-mono">{{ markerCount }} 个</b>
        </div>
      </div>

      <div v-else-if="tool.key === 'select'" class="panel-block">
        <div class="tip-card">
          <span class="tip-card__icon"><ToolIcon name="select" :size="16" /></span>
          <div>
            <strong>选择地图要素</strong>
            <p>在右侧属性面板的要素列表中点击河流或城市标记，查看对应属性。</p>
          </div>
        </div>
        <div class="panel-row">
          <span>可编辑要素</span>
          <b class="wf-mono">{{ state.features.length }} 个</b>
        </div>
      </div>

      <div v-else-if="tool.key === 'river'" class="panel-block">
        <span class="p1-tag">P1 规划中</span>
        <p class="p1-desc">
          河流作为独立线要素保存，坐标使用地图格坐标。当前版本仅支持查看已有河流，
          绘制与编辑将在 P1 版本开放。
        </p>
        <div class="panel-row">
          <span>已有河流</span>
          <b class="wf-mono">{{ state.features.filter((item) => item.type === 'river').length }} 条</b>
        </div>
      </div>

      <div class="tool-panel__foot">
        <span class="wf-dot" />
        已完成渲染、缩放与坐标查看；地形绘制将在下一步接入
      </div>
    </div>
  </aside>
</template>

<style scoped>
.tool-palette {
  display: flex;
  flex: none;
  min-height: 0;
  border-right: 1px solid var(--wf-border);
  background: var(--wf-surface);
}

.tool-rail {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: var(--wf-tool-rail);
  padding: 10px 8px;
  border-right: 1px solid var(--wf-border-soft);
  background: #10141a;
}

.tool-btn {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 3px;
  align-items: center;
  padding: 9px 4px 7px;
  color: var(--wf-text-3);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  transition: all 0.15s ease;
}

.tool-btn:hover {
  color: var(--wf-text-2);
  background: var(--wf-hover);
}

.tool-btn__label {
  display: block;
  max-width: 100%;
  overflow: hidden;
  font-size: 10px;
  line-height: 1.2;
  letter-spacing: 0;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tool-btn__key {
  position: absolute;
  top: 4px;
  right: 5px;
  font-family: var(--wf-mono);
  font-size: 8.5px;
  color: var(--wf-text-4);
  opacity: 0;
  transition: opacity 0.15s ease;
}

.tool-btn:hover .tool-btn__key {
  opacity: 1;
}

.tool-btn--active {
  color: #d6d0ff;
  border-color: rgba(109, 92, 255, 0.45);
  background: linear-gradient(180deg, rgba(109, 92, 255, 0.22), rgba(109, 92, 255, 0.1));
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
}

.tool-btn--active::before {
  position: absolute;
  top: 10px;
  bottom: 10px;
  left: -9px;
  width: 2px;
  content: '';
  border-radius: 2px;
  background: var(--wf-accent);
}

.tool-panel {
  display: flex;
  flex-direction: column;
  width: var(--wf-tool-panel);
  min-height: 0;
  padding: 14px 14px 12px;
  overflow-y: auto;
}

.tool-panel__head {
  padding-bottom: 12px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--wf-border-soft);
}

.tool-panel__kicker {
  font-size: 10px;
  letter-spacing: 0.12em;
  color: var(--wf-text-4);
}

.tool-panel__head h3 {
  display: flex;
  gap: 8px;
  align-items: center;
  margin: 4px 0 4px;
  font-size: 13.5px;
  font-weight: 600;
}

.tool-panel__head kbd {
  padding: 0 5px;
  font-family: var(--wf-mono);
  font-size: 9.5px;
  color: var(--wf-text-3);
  border: 1px solid var(--wf-border);
  border-radius: 4px;
  background: var(--wf-panel-2);
}

.tool-panel__head p {
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--wf-text-3);
}

.panel-block {
  padding-bottom: 14px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--wf-border-soft);
}

.panel-block__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
  font-size: 11.5px;
  color: var(--wf-text-2);
}

.panel-block__head em {
  font-style: normal;
  color: #c3bbff;
}

.level1-tabs {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 4px;
  margin-bottom: 10px;
}

.level1-tab {
  padding: 6px 2px;
  font-size: 10px;
  line-height: 1.3;
  color: var(--wf-text-3);
  cursor: pointer;
  border: 1px solid var(--wf-border);
  border-radius: 6px;
  background: transparent;
}

.level1-tab--active {
  color: #d6d0ff;
  border-color: rgba(109, 92, 255, 0.45);
  background: var(--wf-accent-soft);
}

.terrain-group {
  margin-bottom: 10px;
}

.terrain-group__label {
  margin-bottom: 4px;
  font-size: 10px;
  color: var(--wf-text-4);
}

.terrain-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px;
}

.terrain-item {
  display: flex;
  gap: 6px;
  align-items: center;
  padding: 5px 5px;
  font-size: 10px;
  color: var(--wf-text-3);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  transition: all 0.15s ease;
}

.terrain-item:hover {
  color: var(--wf-text-2);
  background: var(--wf-hover);
}

.terrain-item__swatch {
  flex: none;
  width: 14px;
  height: 14px;
  border-radius: 3px;
  box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.35);
}

.terrain-item__name {
  display: -webkit-box;
  overflow: hidden;
  font-size: 9.5px;
  line-height: 1.35;
  text-align: left;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.terrain-item--active {
  color: var(--wf-text);
  border-color: var(--wf-accent-line);
  background: var(--wf-accent-soft);
}

.terrain-item--active .terrain-item__swatch {
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.35), inset 0 0 0 1px rgba(0, 0, 0, 0.3);
}

.panel-block :deep(.el-slider) {
  --el-slider-height: 4px;
  --el-slider-button-size: 12px;
  --el-slider-button-wrapper-size: 26px;
}

.brush-preview {
  display: flex;
  gap: 10px;
  align-items: center;
  margin-top: 4px;
}

.brush-preview__stage {
  display: grid;
  flex: none;
  place-items: center;
  width: 46px;
  height: 40px;
  border: 1px solid var(--wf-border);
  border-radius: 6px;
  background:
    repeating-linear-gradient(45deg, #141920 0 4px, #171d25 4px 8px);
}

.brush-preview__dot {
  border: 1px solid rgba(255, 255, 255, 0.75);
  border-radius: 50%;
  box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.4);
}

.brush-preview__text {
  font-size: 10.5px;
  line-height: 1.5;
  color: var(--wf-text-3);
}

.tip-card {
  display: flex;
  gap: 9px;
  padding: 10px;
  border: 1px solid var(--wf-border);
  border-radius: 8px;
  background: var(--wf-bg-soft);
}

.tip-card__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 26px;
  height: 26px;
  color: #b0a4ff;
  border-radius: 6px;
  background: var(--wf-accent-soft);
}

.tip-card strong {
  display: block;
  margin-bottom: 2px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--wf-text-2);
}

.tip-card p {
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--wf-text-4);
}

.panel-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 8px;
  font-size: 11px;
  color: var(--wf-text-3);
}

.panel-row b {
  font-weight: 500;
  color: var(--wf-text-2);
}

.p1-tag {
  display: inline-block;
  padding: 1px 7px;
  margin-bottom: 8px;
  font-size: 10px;
  color: #e6bf74;
  border: 1px solid rgba(232, 179, 74, 0.35);
  border-radius: 4px;
  background: rgba(232, 179, 74, 0.1);
}

.p1-desc {
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--wf-text-4);
}

.tool-panel__foot {
  display: flex;
  gap: 6px;
  align-items: center;
  margin-top: auto;
  padding-top: 10px;
  font-size: 10px;
  color: var(--wf-text-4);
}

.tool-panel__foot .wf-dot {
  background: var(--wf-warning);
}
</style>
