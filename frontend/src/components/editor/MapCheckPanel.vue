<script setup>
import { computed, onMounted, ref } from 'vue'
import { editorStore as store } from '@/stores/editorStore'
import { checkMap, fetchMapRules } from '@/services/mapService'

const STORAGE_KEY = 'worldforge.check.disabledRules'

const FALLBACK_RULES = [
  { id: 'river_continuity', label: '河流路径连续性', description: '检查河流节点是否断裂。' },
  { id: 'river_elevation', label: '河流流向与高程', description: '检查河流是否逆流。' },
  { id: 'lake_boundary', label: '湖泊边界完整性', description: '检查湖泊贴边、过小或与海洋连通。' },
  { id: 'mountain_region', label: '山脉区域检查', description: '检查孤立山峰与高山临海。' },
  { id: 'feature_properties', label: '地图要素属性完整性', description: '检查要素名称、图层、几何与属性。' },
]

const state = store.state
const rules = ref(FALLBACK_RULES.map((rule) => ({ ...rule, enabled: true })))
const result = ref(null)
const loading = ref(false)
const error = ref('')

const summary = computed(
  () => result.value?.summary ?? { error: 0, warning: 0, normal_rules: 0 },
)

const issues = computed(() => {
  const list = [...(result.value?.issues ?? [])]
  return list.sort((left, right) => {
    if (left.severity === right.severity) return 0
    return left.severity === 'error' ? -1 : 1
  })
})

const ruleLabels = computed(() =>
  rules.value.reduce((map, rule) => {
    map[rule.id] = rule.label
    return map
  }, {}),
)

function readDisabledRules() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]')
    return new Set(Array.isArray(parsed) ? parsed : [])
  } catch {
    return new Set()
  }
}

function writeDisabledRules() {
  const disabled = rules.value.filter((rule) => !rule.enabled).map((rule) => rule.id)
  localStorage.setItem(STORAGE_KEY, JSON.stringify(disabled))
}

async function loadRules() {
  const disabled = readDisabledRules()
  try {
    const payload = await fetchMapRules()
    const definitions = payload?.rules ?? []
    if (definitions.length) {
      rules.value = definitions.map((rule) => ({
        ...rule,
        enabled: !disabled.has(rule.id),
      }))
      return
    }
  } catch (loadError) {
    console.warn('[WorldForge] 规则目录加载失败，使用内置规则', loadError)
  }
  rules.value = FALLBACK_RULES.map((rule) => ({
    ...rule,
    enabled: !disabled.has(rule.id),
  }))
}

async function runCheck() {
  if (!state.document || !state.mapId) {
    error.value = '地图尚未加载完成，无法执行检查'
    return
  }
  loading.value = true
  error.value = ''
  try {
    const disabled = rules.value.filter((rule) => !rule.enabled).map((rule) => rule.id)
    result.value = await checkMap(state.mapId, await store.documentPayload(), disabled)
  } catch (checkError) {
    console.error('[WorldForge] 地图规则检查失败', checkError)
    error.value = checkError?.message || '规则检查失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

function handleToggle() {
  writeDisabledRules()
  runCheck()
}

function severityLabel(severity) {
  return severity === 'error' ? '错误' : '警告'
}

function issueTitle(issue) {
  return issue.feature_name || ruleLabels.value[issue.rule] || '地图问题'
}

onMounted(async () => {
  await loadRules()
  await runCheck()
})
</script>

<template>
  <div class="check-panel">
    <section class="section">
      <div class="section__head">
        <h4>地图规则检查</h4>
        <el-button size="small" :loading="loading" @click="runCheck">重新检查</el-button>
      </div>
      <p class="hint">关闭规则可兼容魔法、浮空大陆等幻想设定；检查不会修改地图。</p>

      <div class="summary">
        <div class="summary__card is-error">
          <strong>{{ summary.error }}</strong>
          <span>错误</span>
        </div>
        <div class="summary__card is-warning">
          <strong>{{ summary.warning }}</strong>
          <span>警告</span>
        </div>
        <div class="summary__card is-normal">
          <strong>{{ summary.normal_rules }}</strong>
          <span>正常规则</span>
        </div>
      </div>

      <el-alert
        v-if="error"
        :title="error"
        type="error"
        :closable="false"
        show-icon
        class="check-alert"
      />

      <div class="rules">
        <div v-for="rule in rules" :key="rule.id" class="rule">
          <div class="rule__text">
            <span class="rule__dot" :class="`is-${rule.enabled ? 'on' : 'off'}`" />
            <div>
              <strong>{{ rule.label }}</strong>
              <em>{{ rule.description }}</em>
            </div>
          </div>
          <el-switch
            v-model="rule.enabled"
            size="small"
            :aria-label="`启用${rule.label}`"
            @change="handleToggle"
          />
        </div>
      </div>
    </section>

    <section class="section">
      <div class="section__head">
        <h4>检查结果</h4>
        <span class="tag">{{ issues.length }} 项</span>
      </div>

      <div v-if="loading && !result" class="empty">正在检查地图…</div>
      <div v-else-if="!issues.length" class="empty">
        <span class="empty__icon"><el-icon><CircleCheck /></el-icon></span>
        <p>启用的规则全部通过，没有发现错误或警告。</p>
      </div>

      <ul v-else class="issues">
        <li v-for="(issue, index) in issues" :key="`${issue.rule}-${index}`" class="issue">
          <span class="issue__severity" :class="`is-${issue.severity}`">
            {{ severityLabel(issue.severity) }}
          </span>
          <div class="issue__body">
            <strong>{{ issueTitle(issue) }}</strong>
            <p>{{ issue.message }}</p>
            <em v-if="issue.location" class="wf-mono">
              坐标 ({{ issue.location[0] }}, {{ issue.location[1] }})
            </em>
          </div>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.check-panel {
  display: flex;
  flex-direction: column;
}

.hint {
  margin: 0 0 10px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--wf-text-4);
}

.summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 7px;
  margin-bottom: 10px;
}

.summary__card {
  display: flex;
  flex-direction: column;
  gap: 1px;
  align-items: center;
  padding: 8px 4px;
  border: 1px solid var(--wf-border);
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.02);
}

.summary__card strong {
  font-family: var(--wf-mono);
  font-size: 17px;
  line-height: 1.2;
}

.summary__card span {
  font-size: 10px;
  color: var(--wf-text-4);
}

.summary__card.is-error strong {
  color: #ff9b9b;
}

.summary__card.is-warning strong {
  color: #e6bf74;
}

.summary__card.is-normal strong {
  color: #7fe0b5;
}

.check-alert {
  margin-bottom: 10px;
}

.rules {
  display: grid;
  gap: 6px;
}

.rule {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  justify-content: space-between;
  padding: 8px 0;
  border-bottom: 1px solid var(--wf-border-soft);
}

.rule:last-child {
  border-bottom: 0;
}

.rule__text {
  display: flex;
  gap: 7px;
  min-width: 0;
}

.rule__text strong {
  display: block;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--wf-text-2);
}

.rule__text em {
  display: block;
  margin-top: 2px;
  font-size: 10px;
  font-style: normal;
  line-height: 1.5;
  color: var(--wf-text-4);
}

.rule__dot {
  flex: none;
  width: 6px;
  height: 6px;
  margin-top: 5px;
  border-radius: 50%;
  background: var(--wf-text-4);
}

.rule__dot.is-on {
  background: var(--wf-success);
}

.empty {
  padding: 18px 8px;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--wf-text-3);
  text-align: center;
  border: 1px dashed var(--wf-border);
  border-radius: 7px;
}

.empty__icon {
  font-size: 20px;
  color: var(--wf-success);
}

.empty p {
  margin: 4px 0 0;
}

.issues {
  display: grid;
  gap: 7px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.issue {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  padding: 8px;
  border: 1px solid var(--wf-border-soft);
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.02);
}

.issue__severity {
  flex: none;
  padding: 1px 5px;
  font-size: 9.5px;
  border: 1px solid transparent;
  border-radius: 4px;
}

.issue__severity.is-error {
  color: #ffb3b3;
  border-color: rgba(255, 120, 120, 0.35);
  background: rgba(255, 80, 80, 0.1);
}

.issue__severity.is-warning {
  color: #e6bf74;
  border-color: rgba(232, 179, 74, 0.35);
  background: rgba(232, 179, 74, 0.08);
}

.issue__body {
  min-width: 0;
}

.issue__body strong {
  display: block;
  overflow: hidden;
  font-size: 11px;
  font-weight: 600;
  color: var(--wf-text-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.issue__body p {
  margin: 3px 0 0;
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--wf-text-3);
}

.issue__body em {
  display: block;
  margin-top: 2px;
  font-size: 9.5px;
  font-style: normal;
  color: var(--wf-text-4);
}
</style>
