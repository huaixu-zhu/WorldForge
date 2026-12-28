<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { ElMessage } from 'element-plus'
import {
  fetchImportPlan,
  fetchTiandituStatus,
  importTiandituRegion,
  tiandituDirectTileUrl,
  tiandituSubdomains,
  tiandituTileUrl,
} from '@/services/tiandituService'
import { composeRegionImage } from '@/services/tiandituRaster'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue', 'imported'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const mapEl = ref(null)
const basemap = ref('img')
const size = ref(256)
const name = ref('天地图区域')
const selection = ref(null)
const drawing = ref(false)
const importing = ref(false)
const error = ref('')
const tileError = ref(false)
const browserKey = ref('')
const maxTiles = ref(64)
const progress = ref('')

let map = null
let tileLayer = null
let rectangle = null

const basemaps = [
  { value: 'img', label: '卫星影像' },
  { value: 'vec', label: '矢量地图' },
  { value: 'ter', label: '地形晕渲' },
]

// 线上后端出口 IP 会被天地图 WAF 拦截，必须由浏览器直连瓦片；
// 本地开发时 localhost 不在白名单内，继续走后端代理。
const direct = computed(() => Boolean(browserKey.value) && !isLocalHost())

const bboxText = computed(() => {
  if (!selection.value) return '尚未框选区域'
  const { west, south, east, north } = selection.value
  return `${west.toFixed(5)}, ${south.toFixed(5)} → ${east.toFixed(5)}, ${north.toFixed(5)}`
})

function isLocalHost() {
  const host = window.location.hostname
  return !host || host === 'localhost' || host === '127.0.0.1' || host === '::1'
}

watch(basemap, (value) => {
  if (map) {
    applyTileLayer(value)
  }
})

watch(
  () => props.modelValue,
  (value) => {
    if (!value) return
    error.value = ''
    tileError.value = false
    progress.value = ''
    nextTick(() => {
      if (map) {
        map.invalidateSize()
      }
    })
  },
)

async function loadStatus() {
  try {
    const status = await fetchTiandituStatus()
    browserKey.value = status?.browser_key || ''
    if (status?.max_tiles) maxTiles.value = status.max_tiles
    if (!status?.configured) {
      error.value = '后端尚未配置 TIANDITU_KEY，无法使用天地图导入'
    }
  } catch (err) {
    browserKey.value = ''
  }
}

async function handleOpened() {
  await loadStatus()
  initMap()
}

function applyTileLayer(layerName) {
  if (!map) return
  if (tileLayer) {
    map.removeLayer(tileLayer)
  }
  tileError.value = false
  const options = {
    minZoom: 3,
    maxZoom: 18,
    attribution: '© 天地图',
  }
  if (direct.value) {
    options.subdomains = tiandituSubdomains()
    tileLayer = L.tileLayer(tiandituDirectTileUrl(layerName, browserKey.value), options)
  } else {
    tileLayer = L.tileLayer(tiandituTileUrl(layerName), options)
  }
  tileLayer.addTo(map)
  tileLayer.on('tileerror', () => {
    tileError.value = true
  })
}

function initMap() {
  if (map || !mapEl.value) return
  map = L.map(mapEl.value, {
    center: [34.5, 104],
    zoom: 4,
    zoomControl: true,
    attributionControl: true,
  })
  applyTileLayer(basemap.value)
  map.on('mousedown', handleMouseDown)
}

function destroyMap() {
  stopDrawing()
  if (rectangle) {
    rectangle.remove()
    rectangle = null
  }
  if (tileLayer) {
    tileLayer.remove()
    tileLayer = null
  }
  if (map) {
    map.remove()
    map = null
  }
}

function stopDrawing() {
  drawing.value = false
  if (map) {
    map.dragging.enable()
    map.getContainer().style.cursor = ''
  }
}

function toggleDrawing() {
  if (!map) return
  if (drawing.value) {
    stopDrawing()
  } else {
    clearSelection()
    drawing.value = true
    map.dragging.disable()
    map.getContainer().style.cursor = 'crosshair'
  }
}

function handleMouseDown(event) {
  if (!drawing.value) return
  const start = event.latlng
  let moved = false

  if (rectangle) {
    rectangle.remove()
  }
  rectangle = L.rectangle(L.latLngBounds(start, start), {
    color: '#7fe0b5',
    weight: 2,
    fillOpacity: 0.12,
    interactive: false,
  }).addTo(map)

  const handleMove = (moveEvent) => {
    moved = true
    rectangle.setBounds(L.latLngBounds(start, moveEvent.latlng))
  }

  const handleUp = () => {
    map.off('mousemove', handleMove)
    map.off('mouseup', handleUp)
    const bounds = rectangle.getBounds()
    const next = {
      west: bounds.getWest(),
      south: bounds.getSouth(),
      east: bounds.getEast(),
      north: bounds.getNorth(),
    }
    if (!moved || next.east - next.west < 1e-5 || next.north - next.south < 1e-5) {
      clearSelection()
      ElMessage.warning('框选区域过小，请按住鼠标拖拽出更大的区域')
      stopDrawing()
      return
    }
    selection.value = next
    error.value = ''
    stopDrawing()
  }

  map.on('mousemove', handleMove)
  map.on('mouseup', handleUp)
}

function clearSelection() {
  selection.value = null
  if (rectangle) {
    rectangle.remove()
    rectangle = null
  }
}

async function submit() {
  if (!selection.value) {
    error.value = '请先在地图上拖拽框选一个区域'
    return
  }
  if (!name.value.trim()) {
    error.value = '请输入项目名称'
    return
  }

  importing.value = true
  error.value = ''
  progress.value = ''
  try {
    const payload = {
      name: name.value.trim(),
      width: size.value,
      height: size.value,
      basemap: basemap.value,
      bbox: selection.value,
    }

    if (direct.value) {
      // 浏览器直连天地图拉瓦片，后端只负责像素分类
      const plan = await fetchImportPlan({
        bbox: selection.value,
        max_tiles: maxTiles.value,
      })
      payload.image = await composeRegionImage(plan, {
        basemap: basemap.value,
        key: browserKey.value,
        width: size.value,
        height: size.value,
        onProgress: (done, total) => {
          progress.value = `正在获取瓦片 ${done} / ${total}`
        },
      })
      payload.zoom = plan.zoom

      // 卫星影像与晕渲图缺少可靠的水系边界，额外取同范围矢量底图辅助判定水体
      if (basemap.value !== 'vec') {
        progress.value = '正在获取水系边界'
        try {
          payload.mask_image = await composeRegionImage(plan, {
            basemap: 'vec',
            key: browserKey.value,
            width: size.value,
            height: size.value,
            onProgress: (done, total) => {
              progress.value = `正在获取水系边界 ${done} / ${total}`
            },
          })
        } catch (error) {
          // 水系底图失败不阻塞导入，后端会退回纯影像分类
          console.warn('[WorldForge] 天地图水系边界获取失败，改用影像分类', error)
        }
      }
      progress.value = '正在转换为像素地形'
    }

    const project = await importTiandituRegion(payload)
    ElMessage.success(`项目「${project.name}」已从天地图导入`)
    emit('imported', project)
    visible.value = false
  } catch (err) {
    error.value = err?.message || '天地图导入失败，请稍后重试'
  } finally {
    importing.value = false
    progress.value = ''
  }
}
</script>

<template>
  <el-dialog
    v-model="visible"
    title="从天地图导入区域"
    width="92%"
    top="5vh"
    destroy-on-close
    class="tianditu-dialog"
    @opened="handleOpened"
    @closed="destroyMap"
  >
    <div class="td-layout">
      <div class="td-map-wrap">
        <div ref="mapEl" class="td-map" />
        <div class="td-map-tip">
          拖拽地图移动，滚轮缩放。点击「框选区域」后，在地图上按住鼠标拖出矩形。
        </div>
      </div>

      <aside class="td-panel">
        <label class="td-label">项目名称</label>
        <el-input v-model="name" maxlength="80" show-word-limit />

        <label class="td-label">底图类型</label>
        <el-radio-group v-model="basemap" class="td-basemaps">
          <el-radio-button v-for="item in basemaps" :key="item.value" :value="item.value">
            {{ item.label }}
          </el-radio-button>
        </el-radio-group>

        <label class="td-label">像素尺寸</label>
        <el-select v-model="size" class="td-size">
          <el-option :value="128" label="128 × 128" />
          <el-option :value="256" label="256 × 256" />
          <el-option :value="512" label="512 × 512" />
          <el-option :value="1024" label="1024 × 1024" />
        </el-select>

        <div class="td-selection">
          <span>框选范围（西, 南 → 东, 北）</span>
          <strong>{{ bboxText }}</strong>
        </div>

        <div class="td-actions">
          <el-button :type="drawing ? 'warning' : 'default'" @click="toggleDrawing">
            {{ drawing ? '正在框选…' : '框选区域' }}
          </el-button>
          <el-button :disabled="!selection" @click="clearSelection">清除</el-button>
        </div>

        <el-alert
          v-if="tileError"
          type="warning"
          :closable="false"
          show-icon
          title="天地图瓦片加载失败，请确认 TIANDITU_KEY 与天地图域名白名单"
        />
        <el-alert v-if="error" type="error" :closable="false" show-icon :title="error" />
        <p v-if="progress" class="td-progress">{{ progress }}</p>

        <div class="td-note">
          导入会把区域转换为像素地形，不会保存天地图原始瓦片。分类结果是对影像的近似解释，可通过编辑继续调整。
        </div>

        <el-button
          type="primary"
          class="td-submit"
          :loading="importing"
          :disabled="!selection"
          @click="submit"
        >
          导入并创建项目
        </el-button>
        <p class="td-attribution">地图数据 © 天地图</p>
      </aside>
    </div>
  </el-dialog>
</template>

<style scoped>
.td-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 310px;
  gap: 18px;
}

.td-map-wrap {
  position: relative;
  min-width: 0;
}

.td-map {
  height: 540px;
  overflow: hidden;
  background: #0b0e13;
  border: 1px solid var(--wf-border);
  border-radius: 10px;
}

.td-map-tip {
  padding: 8px 2px 0;
  font-size: 12px;
  color: var(--wf-text-3);
}

.td-panel {
  display: flex;
  flex-direction: column;
  gap: 9px;
  min-width: 0;
}

.td-label {
  margin-top: 4px;
  font-size: 12px;
  color: var(--wf-text-3);
}

.td-basemaps {
  width: 100%;
}

.td-basemaps :deep(.el-radio-button) {
  flex: 1;
}

.td-basemaps :deep(.el-radio-button__inner) {
  width: 100%;
  padding: 8px 4px;
  font-size: 12px;
}

.td-size {
  width: 100%;
}

.td-selection {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px;
  margin-top: 4px;
  font-size: 12px;
  color: var(--wf-text-3);
  background: rgba(127, 224, 181, 0.06);
  border: 1px solid rgba(127, 224, 181, 0.2);
  border-radius: 8px;
}

.td-selection strong {
  font-family: var(--wf-font-mono);
  font-size: 11px;
  font-weight: 500;
  color: var(--wf-text);
  overflow-wrap: anywhere;
}

.td-actions {
  display: flex;
  gap: 8px;
}

.td-actions .el-button {
  flex: 1;
}

.td-note {
  padding: 9px 10px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--wf-text-3);
  background: var(--wf-panel-2);
  border: 1px solid var(--wf-border);
  border-radius: 8px;
}

.td-progress {
  margin: 0;
  font-size: 12px;
  color: var(--wf-accent, #7fe0b5);
}

.td-submit {
  width: 100%;
  margin-top: 2px;
}

.td-attribution {
  margin: 0;
  font-size: 11px;
  color: var(--wf-text-3);
  text-align: center;
}

@media (max-width: 900px) {
  .td-layout {
    grid-template-columns: 1fr;
  }

  .td-map {
    height: 360px;
  }
}
</style>
