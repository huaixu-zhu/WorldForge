<script setup>
import { computed, ref } from 'vue'
import { ElMessageBox } from 'element-plus'
import ToolIcon from './ToolIcon.vue'
import LayerPanel from './LayerPanel.vue'
import GenerationPanel from './GenerationPanel.vue'
import MapCheckPanel from './MapCheckPanel.vue'
import VectorTable from './VectorTable.vue'
import { editorStore as store } from '@/stores/editorStore'
import { formatNumber } from '@/utils/format'
import { featureArea } from '@/map/geometry'

const emit = defineEmits(['regenerate'])

const state = store.state
const selected = store.selectedFeature
const activeTab = ref('properties')

const tabs = [
  { key: 'properties', label: '属性' },
  { key: 'table', label: '属性表' },
  { key: 'layers', label: '图层' },
  { key: 'params', label: '生成参数' },
  { key: 'check', label: '检查' },
]

const FEATURE_LABELS = {
  river: '河流（线要素）',
  marker: '城市标记（点要素）',
  region: '自定义区域（面要素）',
}

const ELEMENT_LABELS = {
  river: '线要素',
  marker: '点要素',
  region: '面要素',
}

const visibleLayerCount = computed(() => state.layers.filter((layer) => layer.visible).length)
const cellCount = computed(() => formatNumber(state.width * state.height))
const modeLabel = computed(() => {
  if (state.mode === 'random') return '随机生成'
  if (state.mode === 'imported') return '天地图导入'
  return '空白底图'
})

const featureTypeLabel = computed(
  () => FEATURE_LABELS[selected.value?.type] ?? '未知要素',
)
const featureElementLabel = computed(() => ELEMENT_LABELS[selected.value?.type] ?? '要素')

const featureCoordText = computed(() => {
  const feature = selected.value
  if (!feature) return '—'
  const coordinates = feature.geometry?.coordinates ?? []
  if (feature.type === 'river') {
    const first = coordinates[0] ?? [0, 0]
    const last = coordinates[coordinates.length - 1] ?? [0, 0]
    return `(${first[0]}, ${first[1]}) → (${last[0]}, ${last[1]}) · ${coordinates.length} 点`
  }
  if (feature.type === 'region') {
    const ring = coordinates[0] ?? []
    const area = featureArea(feature)
    return `${Math.max(0, ring.length - 1)} 顶点 · ${area.toFixed(1)} 格²`
  }
  const point = coordinates[0] ?? [0, 0]
  return `(${point[0]}, ${point[1]})`
})

function layerName(layerId) {
  return state.layers.find((layer) => layer.id === layerId)?.name ?? '—'
}

function featureIcon(feature) {
  if (feature.type === 'river') return 'river'
  if (feature.type === 'region') return 'vector'
  return 'city'
}

function featureTypeShort(feature) {
  if (feature.type === 'river') return '河流'
  if (feature.type === 'region') return '矢量区域'
  return '城市'
}

function featureSummary(feature) {
  const coordinates = feature.geometry?.coordinates ?? []
  if (feature.type === 'river') {
    const first = coordinates[0] ?? [0, 0]
    return `${first[0]}, ${first[1]} 起 · ${coordinates.length} 点`
  }
  if (feature.type === 'region') {
    const ring = coordinates[0] ?? []
    return `${Math.max(0, ring.length - 1)} 顶点 · ${featureArea(feature).toFixed(1)} 格²`
  }
  const point = coordinates[0] ?? [0, 0]
  return `(${point[0]}, ${point[1]})`
}

async function handleRemove(feature) {
  if (!feature) return
  try {
    await ElMessageBox.confirm(`确定删除要素「${feature.name}」吗？`, '删除要素', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  store.removeFeature(feature.id)
}
</script>

<template>
  <aside class="inspector">
    <div class="inspector__tabs">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        class="inspector__tab"
        :class="{ 'inspector__tab--active': activeTab === tab.key }"
        @click="activeTab = tab.key"
      >
        {{ tab.label }}
        <span v-if="tab.key === 'layers'" class="inspector__tab-badge">{{ visibleLayerCount }}</span>
      </button>
    </div>

    <div class="inspector__body">
      <template v-if="activeTab === 'properties'">
        <section v-if="selected" class="section">
          <div class="section__head">
            <h4>选中要素</h4>
            <span class="tag tag--accent">{{ featureElementLabel }}</span>
          </div>

          <dl class="kv">
            <div>
              <dt>名称</dt>
              <dd>
                <el-input
                  size="small"
                  :model-value="selected.name"
                  @change="(value) => store.renameFeature(selected.id, value)"
                />
              </dd>
            </div>
            <div>
              <dt>要素类型</dt>
              <dd>{{ featureTypeLabel }}</dd>
            </div>
            <div>
              <dt>所属图层</dt>
              <dd>{{ layerName(selected.layer_id) }}</dd>
            </div>
            <div>
              <dt>坐标</dt>
              <dd class="wf-mono">{{ featureCoordText }}</dd>
            </div>
            <div>
              <dt>要素 ID</dt>
              <dd class="wf-mono kv__ellipsis">{{ selected.id }}</dd>
            </div>
            <div v-for="(value, key) in selected.properties || {}" :key="key">
              <dt>{{ key }}</dt>
              <dd>
                <el-input
                  size="small"
                  :model-value="String(value)"
                  @change="(next) => store.setFeatureProperty(selected.id, key, next)"
                />
              </dd>
            </div>
          </dl>

          <div v-if="selected.type === 'region'" class="section__actions">
            <el-button size="small" type="danger" plain @click="handleRemove(selected)">
              删除该矢量区域
            </el-button>
          </div>

          <p class="section__note">修改后会标记为未保存，请在顶部工具栏保存地图。</p>
        </section>

        <section v-else class="section">
          <div class="section__head">
            <h4>选中要素</h4>
          </div>
          <div class="empty-tip">
            <span class="empty-tip__icon"><ToolIcon name="select" :size="16" /></span>
            <p>未选中任何要素。请在下方「地图要素」列表中选择河流或城市标记，查看其属性。</p>
          </div>
        </section>

        <section class="section">
          <div class="section__head">
            <h4>地图信息</h4>
            <span class="tag">只读</span>
          </div>
          <dl class="kv">
            <div>
              <dt>地图名称</dt>
              <dd>{{ state.projectName }}</dd>
            </div>
            <div>
              <dt>地图尺寸</dt>
              <dd class="wf-mono">{{ state.width }} × {{ state.height }}</dd>
            </div>
            <div>
              <dt>总格数</dt>
              <dd class="wf-mono">{{ cellCount }}</dd>
            </div>
            <div>
              <dt>生成方式</dt>
              <dd>{{ modeLabel }}</dd>
            </div>
            <div>
              <dt>随机种子</dt>
              <dd class="wf-mono">{{ state.seed ?? '—' }}</dd>
            </div>
            <div>
              <dt>坐标系</dt>
              <dd class="wf-mono">grid · top_left</dd>
            </div>
          </dl>
        </section>

        <section class="section">
          <div class="section__head">
            <h4>地图要素</h4>
            <span class="tag">{{ state.features.length }} 个</span>
          </div>
          <div class="feature-list">
            <button
              v-for="feature in state.features"
              :key="feature.id"
              type="button"
              class="feature-item"
              :class="{ 'feature-item--active': state.selectedFeatureId === feature.id }"
              @click="store.selectFeature(feature.id)"
            >
              <span class="feature-item__icon">
                <ToolIcon :name="featureIcon(feature)" :size="15" />
              </span>
              <span class="feature-item__text">
                <strong>{{ feature.name }}</strong>
                <em>{{ featureTypeShort(feature) }} · {{ featureSummary(feature) }}</em>
              </span>
              <el-icon class="feature-item__arrow"><ArrowRight /></el-icon>
            </button>
          </div>
        </section>
      </template>

      <VectorTable v-else-if="activeTab === 'table'" />
      <LayerPanel v-else-if="activeTab === 'layers'" />
      <MapCheckPanel v-else-if="activeTab === 'check'" />
      <GenerationPanel v-else @regenerate="emit('regenerate')" />
    </div>
  </aside>
</template>

<style scoped>
.inspector {
  display: flex;
  flex-direction: column;
  flex: none;
  width: var(--wf-inspector);
  min-height: 0;
  border-left: 1px solid var(--wf-border);
  background: var(--wf-surface);
}

.inspector__tabs {
  display: flex;
  flex: none;
  gap: 2px;
  padding: 8px 10px;
  border-bottom: 1px solid var(--wf-border-soft);
}

.inspector__tab {
  flex: 1;
  padding: 6px 2px;
  font-size: 11px;
  color: var(--wf-text-3);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  transition: all 0.15s ease;
  white-space: nowrap;
}

.inspector__tab:hover {
  color: var(--wf-text-2);
  background: var(--wf-hover);
}

.inspector__tab--active {
  color: #ded9ff;
  border-color: rgba(109, 92, 255, 0.38);
  background: var(--wf-accent-soft);
}

.inspector__tab-badge {
  padding: 0 4px;
  margin-left: 3px;
  font-family: var(--wf-mono);
  font-size: 9px;
  color: var(--wf-text-3);
  border-radius: 3px;
  background: rgba(255, 255, 255, 0.06);
}

.inspector__body {
  flex: 1;
  min-height: 0;
  padding: 4px 14px 20px;
  overflow-y: auto;
}

.section {
  padding: 14px 0;
  border-bottom: 1px solid var(--wf-border-soft);
}

.section:last-child {
  border-bottom: 0;
}

.section__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.section__head h4 {
  font-size: 12px;
  font-weight: 600;
  color: var(--wf-text-2);
  letter-spacing: 0.02em;
}

.tag {
  padding: 1px 6px;
  font-size: 9.5px;
  color: var(--wf-text-4);
  border: 1px solid var(--wf-border);
  border-radius: 4px;
}

.tag--accent {
  color: #c0b6ff;
  border-color: rgba(109, 92, 255, 0.36);
  background: rgba(109, 92, 255, 0.1);
}

.kv {
  display: grid;
  gap: 7px;
  padding: 0;
  margin: 0;
}

.kv div {
  display: flex;
  gap: 10px;
  align-items: baseline;
  justify-content: space-between;
  font-size: 11.5px;
}

.kv dt {
  flex: none;
  color: var(--wf-text-3);
}

.kv dd {
  margin: 0;
  overflow: hidden;
  text-align: right;
  text-overflow: ellipsis;
  color: var(--wf-text-2);
}

.kv__ellipsis {
  max-width: 170px;
  white-space: nowrap;
}

.section__note {
  margin-top: 10px;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--wf-text-4);
}

.section__actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 10px;
}

.empty-tip {
  display: flex;
  gap: 9px;
  padding: 10px;
  border: 1px dashed var(--wf-border-strong);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.015);
}

.empty-tip__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 26px;
  height: 26px;
  color: #b0a4ff;
  border-radius: 6px;
  background: var(--wf-accent-soft);
}

.empty-tip p {
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--wf-text-3);
}

.feature-list {
  display: grid;
  gap: 4px;
}

.feature-item {
  display: flex;
  gap: 9px;
  align-items: center;
  padding: 7px 8px;
  text-align: left;
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 7px;
  background: transparent;
  transition: all 0.15s ease;
}

.feature-item:hover {
  background: var(--wf-hover);
}

.feature-item--active {
  border-color: rgba(109, 92, 255, 0.4);
  background: var(--wf-accent-soft);
}

.feature-item__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 24px;
  height: 24px;
  color: #9fb6e0;
  border-radius: 6px;
  background: rgba(63, 140, 255, 0.1);
}

.feature-item__text {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.feature-item__text strong {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--wf-text);
}

.feature-item__text em {
  font-size: 9.5px;
  font-style: normal;
  color: var(--wf-text-4);
}

.feature-item__arrow {
  flex: none;
  font-size: 11px;
  color: var(--wf-text-4);
}
</style>
