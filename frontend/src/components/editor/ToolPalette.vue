<script setup>
import { computed, ref, watch } from 'vue'
import ToolIcon from './ToolIcon.vue'
import { editorStore as store } from '@/stores/editorStore'
import { EDITOR_TOOLS, VECTOR_MODES } from '@/constants/tools'
import {
  BRUSH_SHAPE_LABELS,
  DEFAULT_TERRAIN,
  TERRAIN_MAP,
  TERRAIN_TREE,
  brushShapeOf,
  terrainColor,
} from '@/constants/terrain'

const state = store.state
const tool = store.currentTool

const GROUP_SHORT = {
  water: '水域',
  land: '陆地',
  urban: '人工地表',
}

const activeGroup = ref('land')
const collapsedSubgroups = ref(new Set())

const showTerrainPalette = computed(() => Boolean(tool.value.brush) && tool.value.key !== 'eraser')
const activeTerrain = computed(() => TERRAIN_MAP[state.activeTerrain] ?? TERRAIN_MAP[DEFAULT_TERRAIN])
const currentGroup = computed(
  () => TERRAIN_TREE.find((group) => group.id === activeGroup.value) ?? TERRAIN_TREE[0],
)
const brushShape = computed(() => brushShapeOf(state.activeTerrain))
const regionCount = computed(() => store.regionFeatures.value.length)
const riverCount = computed(() => state.features.filter((item) => item.type === 'river').length)
const markerCount = computed(() => state.features.filter((item) => item.type === 'marker').length)

const brushSize = computed({
  get: () => state.brushSize,
  set: (value) => store.setBrushSize(value),
})

const vectorColor = computed({
  get: () => state.vectorColor,
  set: (value) => store.setVectorColor(value),
})

const brushPreviewStyle = computed(() => {
  const size = 10 + state.brushSize * 3.4
  const color = tool.value.key === 'eraser' ? '#8b95aa' : terrainColor(state.activeTerrain)
  return {
    width: `${size}px`,
    height: `${size}px`,
    background: tool.value.key === 'eraser' ? 'transparent' : color,
    borderColor:
      tool.value.key === 'eraser' ? 'rgba(233, 236, 244, 0.55)' : 'rgba(255, 255, 255, 0.75)',
  }
})

const brushShapeText = computed(() => BRUSH_SHAPE_LABELS[brushShape.value] ?? '圆形')
const vectorModeHint = computed(
  () => VECTOR_MODES.find((item) => item.key === state.vectorMode)?.hint ?? '',
)

watch(
  () => state.activeTerrain,
  (value) => {
    const level1 = TERRAIN_MAP[value]?.level1
    if (level1) activeGroup.value = level1
  },
)

watch(
  () => state.toolKey,
  () => {
    const currentTool = tool.value
    if (currentTool.group) activeGroup.value = currentTool.group
  },
  { immediate: true },
)

function isSubgroupCollapsed(id) {
  return collapsedSubgroups.value.has(id)
}

function toggleSubgroup(id) {
  const next = new Set(collapsedSubgroups.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  collapsedSubgroups.value = next
}

function selectGroup(id) {
  activeGroup.value = id
  const group = TERRAIN_TREE.find((item) => item.id === id)
  const currentTool = tool.value
  if (currentTool.group && currentTool.group !== id) {
    const target = EDITOR_TOOLS.find((item) => item.group === id)
    if (target) store.setTool(target.key)
  }
  if (group && !group.children.some((child) => child.children.some((item) => item.code === state.activeTerrain))) {
    const first = group.children[0]?.children[0]
    if (first) store.setTerrain(first.code)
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
        @click="store.setTool(item.key)"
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
              @click="selectGroup(group.id)"
            >
              {{ GROUP_SHORT[group.id] || group.label }}
            </button>
          </div>

          <div v-for="level2 in currentGroup.children" :key="level2.id" class="terrain-group">
            <button
              type="button"
              class="terrain-group__head"
              @click="toggleSubgroup(level2.id)"
            >
              <el-icon
                class="terrain-group__chevron"
                :class="{ 'is-open': !isSubgroupCollapsed(level2.id) }"
              >
                <ArrowRight />
              </el-icon>
              <span class="terrain-group__label">{{ level2.label }}</span>
              <span class="terrain-group__count wf-mono">{{ level2.children.length }}</span>
            </button>

            <div v-if="!isSubgroupCollapsed(level2.id)" class="terrain-grid">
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

          <div class="brush-shape">
            <span>笔刷形态</span>
            <b>{{ brushShapeText }}</b>
            <em v-if="brushShape === 'line'">河流与道路会沿拖动方向延伸</em>
          </div>
        </div>
      </template>

      <div v-if="tool.brush" class="panel-block">
        <div class="panel-block__head">
          <span>{{ tool.key === 'eraser' ? '擦除范围' : '笔刷大小' }}</span>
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
                ? '擦除后恢复为打开项目时的原始地物，可撤销'
                : `${brushShapeText}笔刷 · ${activeTerrain.label}`
            }}
          </span>
        </div>
      </div>

      <div v-else-if="tool.key === 'select'" class="panel-block">
        <div class="tip-card">
          <span class="tip-card__icon"><ToolIcon name="select" :size="16" /></span>
          <div>
            <strong>选择与属性编辑</strong>
            <p>点击画布上的自定义区域、河流或标记即可选中；拖动空白处平移视图。</p>
          </div>
        </div>
        <div class="panel-row">
          <span>自定义区域</span>
          <b class="wf-mono">{{ regionCount }} 个</b>
        </div>
        <div class="panel-row">
          <span>河流 / 标记</span>
          <b class="wf-mono">{{ riverCount }} / {{ markerCount }}</b>
        </div>
      </div>

      <div v-else-if="tool.vector" class="panel-block">
        <div class="panel-block__head">
          <span>绘制方式</span>
          <em>{{ vectorModeHint }}</em>
        </div>
        <div class="vector-modes">
          <button
            v-for="mode in VECTOR_MODES"
            :key="mode.key"
            type="button"
            class="vector-mode"
            :class="{ 'vector-mode--active': state.vectorMode === mode.key }"
            @click="store.setVectorMode(mode.key)"
          >
            {{ mode.label }}
          </button>
        </div>

        <div class="panel-row">
          <span>填充样式</span>
          <span class="segmented">
            <button
              type="button"
              :class="{ 'is-active': state.vectorFill }"
              @click="store.setVectorFill(true)"
            >
              实心
            </button>
            <button
              type="button"
              :class="{ 'is-active': !state.vectorFill }"
              @click="store.setVectorFill(false)"
            >
              空心
            </button>
          </span>
        </div>

        <div class="panel-row">
          <span>区域颜色</span>
          <el-color-picker v-model="vectorColor" size="small" />
        </div>

        <div class="tip-card tip-card--soft">
          <span class="tip-card__icon"><ToolIcon name="vector" :size="16" /></span>
          <div>
            <strong>创建后可编辑属性表</strong>
            <p>拖动为矩形/圆形，多边形逐点单击，回到起点或双击闭合。Esc 取消，中键或右键拖动平移。</p>
          </div>
        </div>

        <div class="panel-row">
          <span>已创建区域</span>
          <b class="wf-mono">{{ regionCount }} 个</b>
        </div>
      </div>

      <div class="tool-panel__foot">
        <span class="wf-dot" />
        {{
          tool.vector
            ? '属性表位于右侧「属性表」标签'
            : tool.key === 'eraser'
              ? '撤销快捷键 Ctrl / ⌘ + Z'
              : '绘制结果实时写入地图数据'
        }}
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
  gap: 3px;
  width: var(--wf-tool-rail);
  padding: 10px 8px;
  overflow-y: auto;
  border-right: 1px solid var(--wf-border-soft);
  background: #10141a;
}

.tool-btn {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 3px;
  align-items: center;
  padding: 8px 3px 6px;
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
  width: 100%;
  overflow: hidden;
  font-size: 9.5px;
  line-height: 1.2;
  letter-spacing: 0;
  text-align: center;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tool-btn__key {
  position: absolute;
  top: 3px;
  right: 4px;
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
  top: 8px;
  bottom: 8px;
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
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
  font-size: 11.5px;
  color: var(--wf-text-2);
}

.panel-block__head em {
  font-style: normal;
  text-align: right;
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
  margin-bottom: 8px;
}

.terrain-group__head {
  display: flex;
  gap: 4px;
  align-items: center;
  width: 100%;
  padding: 3px 2px;
  font-size: 10px;
  color: var(--wf-text-4);
  text-align: left;
  cursor: pointer;
  border: 0;
  background: transparent;
}

.terrain-group__head:hover {
  color: var(--wf-text-2);
}

.terrain-group__chevron {
  flex: none;
  font-size: 9px;
  transition: transform 0.15s ease;
}

.terrain-group__chevron.is-open {
  transform: rotate(90deg);
}

.terrain-group__label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.terrain-group__count {
  flex: none;
  font-size: 9px;
  color: var(--wf-text-4);
}

.terrain-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px;
  margin-top: 2px;
}

.terrain-item {
  display: flex;
  gap: 6px;
  align-items: center;
  padding: 5px;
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

.brush-shape {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 8px;
  align-items: center;
  padding-top: 6px;
  margin-top: 4px;
  font-size: 10px;
  color: var(--wf-text-4);
  border-top: 1px dashed var(--wf-border-soft);
}

.brush-shape b {
  font-weight: 500;
  color: #c3bbff;
}

.brush-shape em {
  flex-basis: 100%;
  font-style: normal;
  line-height: 1.5;
  color: var(--wf-text-4);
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
  background: repeating-linear-gradient(45deg, #141920 0 4px, #171d25 4px 8px);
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

.tip-card--soft {
  margin-top: 10px;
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
  gap: 10px;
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

.vector-modes {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px;
  margin-bottom: 6px;
}

.vector-mode {
  padding: 7px 4px;
  font-size: 10.5px;
  color: var(--wf-text-3);
  cursor: pointer;
  border: 1px solid var(--wf-border);
  border-radius: 6px;
  background: transparent;
}

.vector-mode:hover {
  color: var(--wf-text-2);
  background: var(--wf-hover);
}

.vector-mode--active {
  color: #d6d0ff;
  border-color: rgba(109, 92, 255, 0.45);
  background: var(--wf-accent-soft);
}

.segmented {
  display: inline-flex;
  overflow: hidden;
  border: 1px solid var(--wf-border);
  border-radius: 6px;
}

.segmented button {
  padding: 4px 10px;
  font-size: 10px;
  color: var(--wf-text-3);
  cursor: pointer;
  border: 0;
  background: transparent;
}

.segmented button.is-active {
  color: #d6d0ff;
  background: var(--wf-accent-soft);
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
