<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import AppBrand from '@/components/common/AppBrand.vue'
import MapPreview from '@/components/common/MapPreview.vue'
import {
  DEFAULT_GENERATION,
  GENERATION_FIELDS,
  MAP_LIMITS,
  SIZE_PRESETS,
  formatParamValue,
  totalCells,
  validateMapSize,
} from '@/constants/generation'
import { projectStore } from '@/stores/projectStore'
import { fetchMap, generateMap, saveMap } from '@/services/mapService'
import { formatNumber, hashHue } from '@/utils/format'

const route = useRoute()
const router = useRouter()

const currentProject = ref(null)
const loadingProject = ref(false)
const generating = ref(false)

const form = reactive({
  name: '',
  description: '',
  width: 256,
  height: 256,
  mode: 'random',
  seed: DEFAULT_GENERATION.seed,
  params: { ...DEFAULT_GENERATION },
})

onMounted(async () => {
  const projectId = route.query.projectId
  if (!projectId) return

  loadingProject.value = true
  try {
    const project = await projectStore.fetchProject(projectId)
    currentProject.value = project
    form.name = project.name
    form.description = project.description || ''
    form.width = project.width
    form.height = project.height

    const payload = await fetchMap(project.map_id)
    const generation = payload.map_data.generation || {}
    if (generation.mode === 'blank') {
      form.mode = 'blank'
    } else if (generation.mode) {
      form.mode = 'random'
    }
    if (generation.seed !== null && generation.seed !== undefined) {
      form.seed = generation.seed
    }
    form.params = { ...DEFAULT_GENERATION, ...(generation.parameters || {}) }
  } catch (error) {
    ElMessage.error(`项目加载失败：${error?.message || '请确认后端服务已启动'}`)
  } finally {
    loadingProject.value = false
  }
})

const isRandom = computed(() => form.mode === 'random')
const cellCount = computed(() => totalCells(Number(form.width), Number(form.height)))
const sizeError = computed(() => validateMapSize(Number(form.width), Number(form.height)))
const cellRatio = computed(() => Math.min(100, Math.round((cellCount.value / MAP_LIMITS.maxCells) * 100)))
const previewHue = computed(() => hashHue(currentProject.value?.name ?? form.name ?? 'new world'))
const projectName = computed(() => (currentProject.value?.name ?? form.name) || '未命名项目')

const summaryRows = computed(() => [
  { label: '地图尺寸', value: `${form.width} × ${form.height}` },
  { label: '总格数', value: formatNumber(cellCount.value) },
  { label: '生成方式', value: isRandom.value ? '随机地形生成' : '空白底图' },
  { label: '随机种子', value: isRandom.value ? String(form.seed) : '—' },
])

function applyPreset(preset) {
  form.width = preset.width
  form.height = preset.height
}

function randomizeSeed() {
  form.seed = Math.floor(Math.random() * 2147483647)
  ElMessage.info(`已生成新种子 ${form.seed}`)
}

function resetParams() {
  Object.assign(form.params, DEFAULT_GENERATION)
  ElMessage.success('已恢复默认参数')
}

async function handleGenerate() {
  if (sizeError.value) {
    ElMessage.warning(sizeError.value)
    return
  }

  if (!Number.isInteger(Number(form.seed)) || form.seed < 0 || form.seed > 2147483647) {
    ElMessage.warning('随机种子需为 0–2147483647 之间的整数')
    return
  }

  if (!currentProject.value && !form.name.trim()) {
    ElMessage.warning('请先填写项目名称')
    return
  }

  generating.value = true

  try {
    let project = currentProject.value
    if (!project) {
      project = await projectStore.createProject({
        name: form.name.trim(),
        description: form.description.trim(),
        width: Number(form.width),
        height: Number(form.height),
      })
      currentProject.value = project
    }

    const generationParams = { ...form.params }
    delete generationParams.seed
    const candidate = await generateMap(project.map_id, {
      width: Number(form.width),
      height: Number(form.height),
      mode: form.mode,
      seed: isRandom.value ? Number(form.seed) : DEFAULT_GENERATION.seed,
      ...(isRandom.value ? generationParams : {}),
    })

    // 生成接口只返回候选地图，用户点击生成即视为确认，立即保存到数据库
    await saveMap(project.map_id, candidate.map_data)
    ElMessage.success(
      isRandom.value ? `已按种子 ${form.seed} 生成并保存地图` : '空白底图已保存',
    )
    router.push(`/editor/${project.id}`)
  } catch (error) {
    ElMessage.error(`地图生成失败：${error?.message || '请稍后重试'}`)
  } finally {
    generating.value = false
  }
}
</script>

<template>
  <div class="create-page">
    <div class="wf-ambient" />

    <header class="page-nav">
      <div class="page-nav__inner">
        <div class="page-nav__left">
          <AppBrand />
          <span class="page-nav__divider" />
          <nav class="crumbs">
            <router-link to="/projects">项目管理</router-link>
            <span>/</span>
            <span class="crumbs__current">{{ projectName }}</span>
            <span>/</span>
            <span class="crumbs__current">地图创建</span>
          </nav>
        </div>
        <div class="page-nav__actions">
          <el-button @click="router.push('/projects')">返回项目列表</el-button>
        </div>
      </div>
    </header>

    <main class="create-main">
      <div class="create-layout" v-loading="loadingProject">
        <div class="create-form">
          <div class="page-head">
            <span class="wf-kicker">地图创建</span>
            <h1>{{ currentProject ? `为「${currentProject.name}」生成地图` : '创建新的地图项目' }}</h1>
            <p>设定地图尺寸与生成方式，调整参数后即可生成第一版地形并进入编辑器。</p>
          </div>

          <section class="panel">
            <div class="panel__head">
              <span class="panel__step">01</span>
              <div>
                <h2>基本信息</h2>
                <p>项目名称与地图尺寸，尺寸创建后仍可重新生成调整。</p>
              </div>
            </div>

            <div class="field">
              <label>项目名称</label>
              <el-input
                v-model="form.name"
                maxlength="80"
                show-word-limit
                :disabled="!!currentProject"
                placeholder="例如：北境大陆"
              />
              <span v-if="currentProject" class="field__hint">
                已存在项目名称，如需修改请回到项目管理页重命名。
              </span>
            </div>

            <div class="field">
              <label>项目简介</label>
              <el-input
                v-model="form.description"
                type="textarea"
                :rows="2"
                maxlength="500"
                resize="none"
                :disabled="!!currentProject"
                placeholder="可选，记录这个世界的用途与设定"
              />
            </div>

            <div class="field">
              <label>地图尺寸（格）</label>
              <div class="size-inputs">
                <el-input-number
                  v-model="form.width"
                  :min="MAP_LIMITS.minSize"
                  :max="MAP_LIMITS.maxSize"
                  :step="64"
                  step-strictly
                  controls-position="right"
                />
                <span class="size-inputs__times">×</span>
                <el-input-number
                  v-model="form.height"
                  :min="MAP_LIMITS.minSize"
                  :max="MAP_LIMITS.maxSize"
                  :step="64"
                  step-strictly
                  controls-position="right"
                />
                <div class="size-presets">
                  <button
                    v-for="preset in SIZE_PRESETS"
                    :key="preset.label"
                    type="button"
                    class="size-preset"
                    :class="{
                      'size-preset--active': form.width === preset.width && form.height === preset.height,
                    }"
                    @click="applyPreset(preset)"
                  >
                    {{ preset.label }}
                  </button>
                </div>
              </div>
              <div class="size-note" :class="{ 'size-note--error': !!sizeError }">
                <span>{{ sizeError || `共 ${formatNumber(cellCount)} 格` }}</span>
                <div class="size-note__bar">
                  <span :style="{ width: `${cellRatio}%` }" />
                </div>
                <span class="wf-mono">上限 {{ formatNumber(MAP_LIMITS.maxCells) }}</span>
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel__head">
              <span class="panel__step">02</span>
              <div>
                <h2>生成方式</h2>
                <p>随机生成会依据参数产生完整地形，空白底图适合完全手绘。</p>
              </div>
            </div>

            <div class="mode-grid">
              <button
                type="button"
                class="mode-card"
                :class="{ 'mode-card--active': form.mode === 'random' }"
                @click="form.mode = 'random'"
              >
                <span class="mode-card__icon"><el-icon><MagicStick /></el-icon></span>
                <div class="mode-card__text">
                  <strong>随机地形生成</strong>
                  <p>基于噪声与种子生成大陆、山脉、森林与水域，可复现。</p>
                </div>
                <span class="mode-card__check" />
              </button>

              <button
                type="button"
                class="mode-card"
                :class="{ 'mode-card--active': form.mode === 'blank' }"
                @click="form.mode = 'blank'"
              >
                <span class="mode-card__icon"><el-icon><Document /></el-icon></span>
                <div class="mode-card__text">
                  <strong>空白底图</strong>
                  <p>所有格子默认为平原，从零开始逐格绘制地形。</p>
                </div>
                <span class="mode-card__check" />
              </button>
            </div>
          </section>

          <section class="panel" :class="{ 'panel--muted': !isRandom }">
            <div class="panel__head">
              <span class="panel__step">03</span>
              <div>
                <h2>随机生成参数</h2>
                <p>参数仅影响生成结果，生成后仍可在编辑器中自由修改。</p>
              </div>
              <el-button class="panel__reset" size="small" text :disabled="!isRandom" @click="resetParams">
                <el-icon><Refresh /></el-icon>
                恢复默认
              </el-button>
            </div>

            <div class="seed-row">
              <div>
                <label>随机种子</label>
                <p>相同参数与种子会生成完全相同的地图数据。</p>
              </div>
              <div class="seed-row__input">
                <el-input-number
                  v-model="form.seed"
                  :min="0"
                  :max="2147483647"
                  :step="1"
                  :disabled="!isRandom"
                  controls-position="right"
                />
                <el-button :disabled="!isRandom" @click="randomizeSeed">
                  <el-icon><RefreshRight /></el-icon>
                  换一个
                </el-button>
              </div>
            </div>

            <div class="param-list">
              <div v-for="field in GENERATION_FIELDS" :key="field.key" class="param-row">
                <div class="param-row__head">
                  <label>{{ field.label }}</label>
                  <span class="wf-mono">{{ formatParamValue(field, form.params[field.key]) }}</span>
                </div>
                <el-slider
                  v-model="form.params[field.key]"
                  :min="field.min"
                  :max="field.max"
                  :step="field.step"
                  :disabled="!isRandom"
                  :show-tooltip="false"
                />
                <p class="param-row__hint">{{ field.hint }}</p>
              </div>
            </div>
          </section>
        </div>

        <aside class="create-aside">
          <div class="summary">
            <div class="summary__preview">
              <MapPreview :width="form.width" :height="form.height" :hue="previewHue" :faded="!isRandom" />
              <span class="summary__badge">{{ isRandom ? '随机生成预览' : '空白底图' }}</span>
            </div>

            <div class="summary__body">
              <h3>{{ projectName }}</h3>
              <p class="summary__desc">
                {{
                  form.description ||
                  '尚未填写项目简介。地图数据将以结构化文档形式保存。'
                }}
              </p>

              <dl class="summary__rows">
                <div v-for="row in summaryRows" :key="row.label">
                  <dt>{{ row.label }}</dt>
                  <dd class="wf-mono">{{ row.value }}</dd>
                </div>
              </dl>

              <div v-if="isRandom" class="summary__chips">
                <span v-for="field in GENERATION_FIELDS" :key="field.key">
                  {{ field.label }} {{ formatParamValue(field, form.params[field.key]) }}
                </span>
              </div>

              <el-button
                type="primary"
                size="large"
                class="summary__action"
                :loading="generating"
                :disabled="!!sizeError"
                @click="handleGenerate"
              >
                {{ isRandom ? '生成地图并进入编辑器' : '创建空白地图并进入编辑器' }}
              </el-button>
              <el-button class="summary__back" text @click="router.push('/projects')">
                取消并返回项目列表
              </el-button>

              <p class="summary__note">
                生成结果会先进入编辑器预览，你可以在编辑器中继续调整或重新生成。
              </p>
            </div>
          </div>
        </aside>
      </div>
    </main>
  </div>
</template>

<style scoped>
.create-page {
  position: relative;
  min-height: 100%;
}

.page-nav {
  position: sticky;
  top: 0;
  z-index: 20;
  border-bottom: 1px solid rgba(37, 45, 58, 0.75);
  background: rgba(10, 12, 16, 0.82);
  backdrop-filter: blur(14px);
}

.page-nav__inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  max-width: 1220px;
  height: 64px;
  padding: 0 32px;
  margin: 0 auto;
}

.page-nav__left {
  display: flex;
  gap: 16px;
  align-items: center;
}

.page-nav__divider {
  width: 1px;
  height: 18px;
  background: var(--wf-border);
}

.crumbs {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 12.5px;
  color: var(--wf-text-4);
}

.crumbs a:hover {
  color: var(--wf-text-2);
}

.crumbs__current {
  color: var(--wf-text-2);
}

.create-main {
  position: relative;
  z-index: 1;
  max-width: 1220px;
  padding: 40px 32px 80px;
  margin: 0 auto;
}

.create-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 352px;
  gap: 24px;
  align-items: start;
}

.page-head {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 24px;
}

.page-head h1 {
  margin-top: 6px;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.01em;
}

.page-head p {
  font-size: 13px;
  color: var(--wf-text-3);
}

.panel {
  padding: 22px 24px 24px;
  margin-bottom: 16px;
  border: 1px solid var(--wf-border);
  border-radius: var(--wf-radius);
  background: rgba(22, 27, 35, 0.82);
  transition: opacity 0.2s ease;
}

.panel--muted {
  opacity: 0.72;
}

.panel__head {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding-bottom: 16px;
  margin-bottom: 18px;
  border-bottom: 1px solid var(--wf-border-soft);
}

.panel__step {
  padding: 1px 7px;
  font-family: var(--wf-mono);
  font-size: 11px;
  color: #b5abff;
  border: 1px solid rgba(109, 92, 255, 0.35);
  border-radius: 5px;
  background: var(--wf-accent-soft);
}

.panel__head h2 {
  font-size: 15px;
  font-weight: 600;
}

.panel__head p {
  margin-top: 2px;
  font-size: 12px;
  color: var(--wf-text-3);
}

.panel__reset {
  margin-left: auto;
}

.field {
  margin-bottom: 18px;
}

.field:last-child {
  margin-bottom: 0;
}

.field > label {
  display: block;
  margin-bottom: 7px;
  font-size: 12.5px;
  color: var(--wf-text-2);
}

.field__hint {
  display: block;
  margin-top: 6px;
  font-size: 11.5px;
  color: var(--wf-text-4);
}

.size-inputs {
  display: flex;
  gap: 10px;
  align-items: center;
}

.size-inputs :deep(.el-input-number) {
  width: 148px;
}

.size-inputs__times {
  color: var(--wf-text-4);
}

.size-presets {
  display: flex;
  gap: 6px;
  margin-left: auto;
}

.size-preset {
  padding: 5px 12px;
  font-family: var(--wf-mono);
  font-size: 11.5px;
  color: var(--wf-text-2);
  cursor: pointer;
  border: 1px solid var(--wf-border);
  border-radius: 6px;
  background: var(--wf-surface);
  transition: all 0.15s ease;
}

.size-preset:hover {
  border-color: var(--wf-border-strong);
  color: var(--wf-text);
}

.size-preset--active {
  color: #d3cdff;
  border-color: var(--wf-accent-line);
  background: var(--wf-accent-soft);
}

.size-note {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-top: 10px;
  font-size: 11.5px;
  color: var(--wf-text-3);
}

.size-note__bar {
  flex: 1;
  height: 3px;
  overflow: hidden;
  border-radius: 999px;
  background: #232b38;
}

.size-note__bar span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #6d5cff, #3f8cff);
}

.size-note--error {
  color: var(--wf-danger);
}

/* 生成方式 */
.mode-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.mode-card {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 16px;
  text-align: left;
  cursor: pointer;
  border: 1px solid var(--wf-border);
  border-radius: var(--wf-radius);
  background: var(--wf-surface);
  transition: border-color 0.15s ease, background 0.15s ease;
}

.mode-card:hover {
  border-color: var(--wf-border-strong);
}

.mode-card--active {
  border-color: var(--wf-accent-line);
  background: linear-gradient(180deg, rgba(109, 92, 255, 0.14), rgba(109, 92, 255, 0.05));
}

.mode-card__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 32px;
  height: 32px;
  color: #b0a4ff;
  border: 1px solid rgba(109, 92, 255, 0.3);
  border-radius: 8px;
  background: rgba(109, 92, 255, 0.12);
}

.mode-card__text strong {
  display: block;
  margin-bottom: 4px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--wf-text);
}

.mode-card__text p {
  font-size: 12px;
  line-height: 1.6;
  color: var(--wf-text-3);
}

.mode-card__check {
  flex: none;
  width: 15px;
  height: 15px;
  margin-left: auto;
  border: 1px solid var(--wf-border-strong);
  border-radius: 50%;
  transition: all 0.15s ease;
}

.mode-card--active .mode-card__check {
  border-color: #6d5cff;
  background: radial-gradient(circle at center, #fff 0 3px, #6d5cff 3.5px 100%);
}

/* 参数 */
.seed-row {
  display: flex;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  margin-bottom: 18px;
  border: 1px solid var(--wf-border-soft);
  border-radius: 8px;
  background: var(--wf-bg-soft);
}

.seed-row label {
  font-size: 12.5px;
  color: var(--wf-text-2);
}

.seed-row p {
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--wf-text-4);
}

.seed-row__input {
  display: flex;
  gap: 8px;
  align-items: center;
}

.seed-row__input :deep(.el-input-number) {
  width: 160px;
}

.param-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 28px;
}

.param-row {
  padding: 10px 0 12px;
}

.param-row__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12.5px;
  color: var(--wf-text-2);
}

.param-row__head span {
  color: #c3bbff;
}

.param-row :deep(.el-slider) {
  --el-slider-height: 4px;
  --el-slider-button-size: 12px;
  --el-slider-button-wrapper-size: 28px;
  margin-top: 2px;
}

.param-row__hint {
  font-size: 11px;
  line-height: 1.55;
  color: var(--wf-text-4);
}

/* 右侧摘要 */
.create-aside {
  position: sticky;
  top: 88px;
}

.summary {
  overflow: hidden;
  border: 1px solid var(--wf-border);
  border-radius: var(--wf-radius-lg);
  background: var(--wf-panel);
  box-shadow: var(--wf-shadow-md);
}

.summary__preview {
  position: relative;
  height: 176px;
  overflow: hidden;
  border-bottom: 1px solid var(--wf-border-soft);
  background: #0d1319;
}

.summary__preview :deep(.map-preview) {
  height: 100%;
  aspect-ratio: auto !important;
  border-radius: 0;
}

.summary__badge {
  position: absolute;
  top: 10px;
  left: 10px;
  padding: 2px 8px;
  font-size: 10.5px;
  color: var(--wf-text-2);
  border: 1px solid var(--wf-border-strong);
  border-radius: 999px;
  background: rgba(14, 17, 23, 0.78);
  backdrop-filter: blur(6px);
}

.summary__body {
  padding: 18px 18px 20px;
}

.summary__body h3 {
  font-size: 15px;
  font-weight: 600;
}

.summary__desc {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--wf-text-3);
}

.summary__rows {
  display: grid;
  gap: 8px;
  padding: 14px 0;
  margin: 14px 0;
  border-top: 1px solid var(--wf-border-soft);
  border-bottom: 1px solid var(--wf-border-soft);
}

.summary__rows div {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
}

.summary__rows dt {
  color: var(--wf-text-3);
}

.summary__rows dd {
  margin: 0;
  color: var(--wf-text);
}

.summary__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 16px;
}

.summary__chips span {
  padding: 2px 8px;
  font-size: 11px;
  color: var(--wf-text-2);
  border: 1px solid var(--wf-border);
  border-radius: 999px;
  background: var(--wf-surface);
}

.summary__action {
  width: 100%;
}

.summary__back {
  width: 100%;
  margin-top: 8px;
}

.summary__note {
  margin-top: 12px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--wf-text-4);
}

@media (max-width: 1080px) {
  .create-layout {
    grid-template-columns: 1fr;
  }

  .create-aside {
    position: static;
  }

  .param-list {
    grid-template-columns: 1fr;
  }

  .size-inputs {
    flex-wrap: wrap;
  }

  .size-presets {
    margin-left: 0;
  }
}
</style>
