<script setup>
import { computed, ref } from 'vue'
import { editorStore as store } from '@/stores/editorStore'
import {
  TERRAIN_TREE,
  TERRAINS,
  codesOfGroup,
  isTerrainVisible,
} from '@/constants/terrain'

const state = store.state

const TYPE_LABEL = {
  water: '水域与线要素',
  annotation: '标注与标记',
  custom: '自定义矢量',
}

const featureLayers = computed(() =>
  state.layers.filter((layer) => !['terrain', 'ecology'].includes(layer.type)),
)

const visibleTerrainCount = computed(
  () => TERRAINS.filter((item) => isTerrainVisible(state.terrainVisibility, item.value)).length,
)

const ALL_GROUP_IDS = TERRAIN_TREE.map((group) => group.id)
const ALL_SUBGROUP_IDS = TERRAIN_TREE.flatMap((group) =>
  group.children.map((child) => child.id),
)

const expandedGroups = ref(new Set(ALL_GROUP_IDS))
const expandedSubgroups = ref(new Set(ALL_SUBGROUP_IDS))

function toggleSection(setRef, id) {
  const next = new Set(setRef.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  setRef.value = next
}

function expandAll() {
  expandedGroups.value = new Set(ALL_GROUP_IDS)
  expandedSubgroups.value = new Set(ALL_SUBGROUP_IDS)
}

function collapseAll() {
  expandedGroups.value = new Set()
  expandedSubgroups.value = new Set()
}

function groupVisibleCount(groupId) {
  return codesOfGroup(groupId).filter((code) =>
    isTerrainVisible(state.terrainVisibility, code),
  ).length
}

function groupCodesCount(groupId) {
  return codesOfGroup(groupId).length
}

function groupChecked(groupId) {
  const total = groupCodesCount(groupId)
  return total > 0 && groupVisibleCount(groupId) === total
}

function groupIndeterminate(groupId) {
  const visible = groupVisibleCount(groupId)
  return visible > 0 && visible < groupCodesCount(groupId)
}

function toggleGroup(groupId) {
  store.setTerrainVisibility(groupId, !groupChecked(groupId))
}

function codeVisible(code) {
  return isTerrainVisible(state.terrainVisibility, code)
}

function toggleCode(code) {
  store.setTerrainCodeVisibility(code, !codeVisible(code))
}
</script>

<template>
  <div class="layers">
    <section class="section">
      <div class="section__head">
        <h4>地物分级</h4>
        <span class="tag">{{ visibleTerrainCount }} / {{ TERRAINS.length }} 可见</span>
      </div>

      <div class="tree-actions">
        <button type="button" class="link" @click="expandAll">展开全部</button>
        <button type="button" class="link" @click="collapseAll">收起全部</button>
        <button
          v-if="visibleTerrainCount < TERRAINS.length"
          type="button"
          class="link"
          @click="store.resetTerrainVisibility()"
        >
          全部恢复显示
        </button>
      </div>

      <div class="tree">
        <div v-for="level1 in TERRAIN_TREE" :key="level1.id" class="group">
          <div class="node node--level1">
            <button
              type="button"
              class="chevron"
              :class="{ 'chevron--open': expandedGroups.has(level1.id) }"
              @click="toggleSection(expandedGroups, level1.id)"
            >
              <el-icon><ArrowRight /></el-icon>
            </button>
            <el-checkbox
              :model-value="groupChecked(level1.id)"
              :indeterminate="groupIndeterminate(level1.id)"
              @change="toggleGroup(level1.id)"
            >
              <span class="node__label">{{ level1.label }}</span>
            </el-checkbox>
            <span class="count wf-mono">
              {{ groupVisibleCount(level1.id) }}/{{ groupCodesCount(level1.id) }}
            </span>
          </div>

          <div v-if="expandedGroups.has(level1.id)" class="children">
            <div v-for="level2 in level1.children" :key="level2.id" class="subgroup">
              <div class="node node--level2">
                <button
                  type="button"
                  class="chevron"
                  :class="{ 'chevron--open': expandedSubgroups.has(level2.id) }"
                  @click="toggleSection(expandedSubgroups, level2.id)"
                >
                  <el-icon><ArrowRight /></el-icon>
                </button>
                <el-checkbox
                  :model-value="groupChecked(level2.id)"
                  :indeterminate="groupIndeterminate(level2.id)"
                  @change="toggleGroup(level2.id)"
                >
                  <span class="node__label">{{ level2.label }}</span>
                </el-checkbox>
                <span class="count wf-mono">
                  {{ groupVisibleCount(level2.id) }}/{{ groupCodesCount(level2.id) }}
                </span>
              </div>

              <div v-if="expandedSubgroups.has(level2.id)" class="codes">
                <button
                  v-for="item in level2.children"
                  :key="item.code"
                  type="button"
                  class="code"
                  :class="{ 'code--off': !codeVisible(item.code) }"
                  @click="toggleCode(item.code)"
                >
                  <span class="code__swatch" :style="{ background: item.color }" />
                  <span class="code__label">{{ item.label }}</span>
                  <el-icon class="code__state">
                    <View v-if="codeVisible(item.code)" />
                    <Hide v-else />
                  </el-icon>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="section__head">
        <h4>要素图层</h4>
        <span class="tag">{{ featureLayers.length }} 个</span>
      </div>

      <div class="layer-list">
        <div
          v-for="layer in featureLayers"
          :key="layer.id"
          class="layer"
          :class="{
            'layer--active': state.activeLayerId === layer.id,
            'layer--hidden': !layer.visible,
          }"
        >
          <div class="layer__head">
            <button type="button" class="layer__pick" @click="store.setActiveLayer(layer.id)">
              <span class="layer__dot" :class="`is-${layer.type}`" />
              <span class="layer__text">
                <strong>{{ layer.name }}</strong>
                <em>{{ TYPE_LABEL[layer.type] || layer.type }}</em>
              </span>
            </button>
            <div class="layer__actions">
              <el-tooltip :content="layer.visible ? '隐藏图层' : '显示图层'" placement="top">
                <button
                  type="button"
                  class="layer__btn"
                  :class="{ 'layer__btn--on': layer.visible }"
                  @click="store.toggleLayerVisibility(layer.id)"
                >
                  <el-icon>
                    <View v-if="layer.visible" />
                    <Hide v-else />
                  </el-icon>
                </button>
              </el-tooltip>
              <el-tooltip :content="layer.locked ? '解锁图层' : '锁定图层'" placement="top">
                <button
                  type="button"
                  class="layer__btn"
                  :class="{ 'layer__btn--on': layer.locked }"
                  @click="store.toggleLayerLock(layer.id)"
                >
                  <el-icon>
                    <Lock v-if="layer.locked" />
                    <Unlock v-else />
                  </el-icon>
                </button>
              </el-tooltip>
            </div>
          </div>

          <div v-if="state.activeLayerId === layer.id" class="layer__opacity">
            <span>不透明度</span>
            <el-slider
              :model-value="Math.round(layer.opacity * 100)"
              :min="0"
              :max="100"
              :show-tooltip="false"
              @input="(value) => store.setLayerOpacity(layer.id, value / 100)"
            />
            <em class="wf-mono">{{ Math.round(layer.opacity * 100) }}%</em>
          </div>
        </div>
      </div>
    </section>

    <section class="section section--note">
      <p class="note">
        地物显隐只影响绘制，不修改底层数据，并随项目一起保存。三级地物可逐项显示或隐藏；
        关闭一级或二级分组会同时隐藏其下全部三级地物。
      </p>
    </section>
  </div>
</template>

<style scoped>
.section {
  padding: 14px 0;
}

.section--note {
  padding-top: 4px;
}

.section__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.section__head h4 {
  font-size: 12px;
  font-weight: 600;
  color: var(--wf-text-2);
}

.tag {
  padding: 1px 6px;
  font-size: 9.5px;
  color: var(--wf-text-4);
  border: 1px solid var(--wf-border);
  border-radius: 4px;
}

.tree-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding-bottom: 8px;
}

.link {
  padding: 0;
  font-size: 10.5px;
  color: #b0a4ff;
  cursor: pointer;
  border: 0;
  background: transparent;
}

.link:hover {
  color: #d6d0ff;
}

.tree {
  display: grid;
  gap: 6px;
}

.group {
  border: 1px solid var(--wf-border);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.015);
}

.node {
  display: flex;
  gap: 4px;
  align-items: center;
  padding: 5px 6px;
}

.node--level2 {
  padding: 3px 6px 3px 16px;
}

.chevron {
  display: grid;
  flex: none;
  place-items: center;
  width: 16px;
  height: 16px;
  font-size: 10px;
  color: var(--wf-text-4);
  cursor: pointer;
  border: 0;
  border-radius: 4px;
  background: transparent;
  transition: transform 0.15s ease;
}

.chevron:hover {
  color: var(--wf-text-2);
  background: var(--wf-hover);
}

.chevron--open {
  transform: rotate(90deg);
}

.node :deep(.el-checkbox) {
  flex: 1;
  min-width: 0;
  height: auto;
}

.node__label {
  font-size: 11px;
  color: var(--wf-text);
  white-space: normal;
}

.node--level1 .node__label {
  font-weight: 600;
}

.count {
  flex: none;
  font-size: 9px;
  color: var(--wf-text-4);
}

.children {
  display: grid;
  gap: 2px;
  padding: 0 6px 6px;
}

.subgroup {
  border-top: 1px solid var(--wf-border-soft);
}

.codes {
  display: grid;
  gap: 2px;
  padding: 2px 0 6px 24px;
}

.code {
  display: flex;
  gap: 7px;
  align-items: center;
  padding: 3px 5px;
  text-align: left;
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 5px;
  background: transparent;
  transition: all 0.15s ease;
}

.code:hover {
  background: var(--wf-hover);
}

.code__swatch {
  flex: none;
  width: 12px;
  height: 12px;
  border-radius: 3px;
  box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.35);
}

.code__label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  font-size: 10.5px;
  color: var(--wf-text-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.code__state {
  flex: none;
  font-size: 11px;
  color: var(--wf-text-4);
}

.code--off .code__label {
  color: var(--wf-text-4);
  text-decoration: line-through;
}

.code--off .code__swatch {
  opacity: 0.25;
}

.layer-list {
  display: grid;
  gap: 4px;
}

.layer {
  padding: 6px 6px 6px 8px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.015);
  transition: all 0.15s ease;
}

.layer--active {
  border-color: rgba(109, 92, 255, 0.35);
  background: rgba(109, 92, 255, 0.09);
}

.layer--hidden .layer__text strong {
  color: var(--wf-text-4);
}

.layer__head {
  display: flex;
  gap: 6px;
  align-items: center;
}

.layer__pick {
  display: flex;
  flex: 1;
  gap: 9px;
  align-items: center;
  padding: 2px 0;
  text-align: left;
  cursor: pointer;
  border: 0;
  background: transparent;
}

.layer__dot {
  flex: none;
  width: 10px;
  height: 10px;
  border-radius: 3px;
  box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.35);
}

.layer__dot.is-water {
  background: linear-gradient(140deg, #408cc6, #1c4a80);
}

.layer__dot.is-annotation {
  background: linear-gradient(140deg, #e4d8a8, #808a9e);
}

.layer__dot.is-custom {
  background: linear-gradient(140deg, #e8c87a, #9c7ca8);
}

.layer__text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.layer__text strong {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--wf-text);
}

.layer__text em {
  font-size: 9.5px;
  font-style: normal;
  color: var(--wf-text-4);
}

.layer__actions {
  display: flex;
  flex: none;
  gap: 2px;
}

.layer__btn {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  font-size: 12px;
  color: var(--wf-text-4);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 5px;
  background: transparent;
  transition: all 0.15s ease;
}

.layer__btn:hover {
  color: var(--wf-text-2);
  background: var(--wf-hover);
}

.layer__btn--on {
  color: var(--wf-text-2);
}

.layer__opacity {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 4px 2px 0;
  font-size: 10px;
  color: var(--wf-text-3);
}

.layer__opacity :deep(.el-slider) {
  --el-slider-height: 3px;
  --el-slider-button-size: 10px;
  --el-slider-button-wrapper-size: 20px;
  flex: 1;
}

.layer__opacity em {
  flex: none;
  width: 30px;
  font-style: normal;
  text-align: right;
  color: var(--wf-text-2);
}

.note {
  font-size: 10.5px;
  line-height: 1.7;
  color: var(--wf-text-4);
}
</style>
