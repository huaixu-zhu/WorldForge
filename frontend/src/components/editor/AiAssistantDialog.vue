<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { editorStore as store } from '@/stores/editorStore'
import { chatWithAi, executeAiActions, fetchAiOperations, getAiStatus } from '@/services/aiService'
import { formatDateTime } from '@/utils/format'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  projectName: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const status = ref(null)
const operations = ref([])
const messages = ref([
  {
    role: 'assistant',
    content: '告诉我你想生成、修改或查询什么。地图修改会先应用到画布，保存后写入数据库。',
  },
])
const input = ref('')
const sending = ref(false)

const ready = computed(
  () => Boolean(status.value?.configured) && !sending.value && Boolean(store.state.mapId),
)

const samples = [
  '生成一张北方多山、南方多森林的南北狭长奇幻大陆',
  '将北方山脉向西延伸',
  '当前地图有多少座湖泊？',
]

const toolLabels = {
  generate_map: '生成地图',
  modify_terrain: '修改地形',
  add_river: '添加河流',
  query_map: '查询地图',
  validate_map: '校验地图',
}

async function loadStatus() {
  try {
    status.value = await getAiStatus()
  } catch (error) {
    console.error('[WorldForge] AI 状态读取失败', error)
    status.value = { configured: false, model: 'deepseek-chat' }
  }
}

async function loadOperations() {
  if (!store.state.mapId) return
  try {
    operations.value = await fetchAiOperations(store.state.mapId)
  } catch (error) {
    console.warn('[WorldForge] AI 操作记录读取失败', error)
    operations.value = []
  }
}

watch(
  () => props.modelValue,
  async (open) => {
    if (!open) return
    await Promise.all([loadStatus(), loadOperations()])
  },
)

function applySamples(text) {
  input.value = text
}

async function applyMap(result) {
  if (!result?.map_data) return false
  const applied = await store.applyAiDocument(result.map_data)
  if (applied) {
    messages.value.push({
      role: 'assistant',
      content: '地图修改已应用到画布。确认无误后，请点击顶部「保存」写入数据库。',
    })
  }
  return applied
}

async function confirmPendingActions(pendingActions, originalMessage) {
  const labels = pendingActions.map((action, index) => `${index + 1}. ${action.label}`).join('\n')

  try {
    await ElMessageBox.confirm(labels, '确认 AI 操作', {
      confirmButtonText: '确认执行',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    messages.value.push({ role: 'assistant', content: '已取消该操作，地图没有变化。' })
    return
  }

  try {
    const result = await executeAiActions({
      mapId: store.state.mapId,
      message: originalMessage,
      actions: pendingActions.map((action) => ({
        name: action.name,
        arguments: action.arguments,
      })),
      mapData: await store.documentPayload(),
    })
    if (result?.message) {
      messages.value.push({ role: 'assistant', content: result.message })
    }
    await applyMap(result)
    ElMessage.success('AI 操作已执行')
  } catch (error) {
    messages.value.push({
      role: 'assistant',
      content: `确认操作失败：${error?.message || '请稍后重试'}`,
    })
    ElMessage.error(`AI 操作失败：${error?.message || '请稍后重试'}`)
  }
}

async function send() {
  const message = input.value.trim()
  if (!message || !ready.value) return
  if (!store.state.document) {
    ElMessage.warning('地图尚未加载完成')
    return
  }

  messages.value.push({ role: 'user', content: message })
  input.value = ''
  sending.value = true

  try {
    const result = await chatWithAi({
      mapId: store.state.mapId,
      message,
      mapData: await store.documentPayload(),
    })

    if (result?.message) {
      messages.value.push({ role: 'assistant', content: result.message })
    }

    if (result?.pending_actions?.length) {
      await confirmPendingActions(result.pending_actions, message)
    } else {
      await applyMap(result)
    }
  } catch (error) {
    const text = error?.message || 'AI 请求失败，请稍后重试'
    messages.value.push({ role: 'assistant', content: `请求失败：${text}` })
    ElMessage.error(text)
  } finally {
    sending.value = false
    await loadOperations()
  }
}
</script>

<template>
  <el-drawer
    v-model="visible"
    direction="rtl"
    size="520px"
    :with-header="false"
    :close-on-click-modal="true"
    class="ai-drawer"
  >
    <div class="ai-panel">
      <header class="ai-head">
        <span class="ai-head__icon">
          <el-icon :size="17"><MagicStick /></el-icon>
        </span>
        <div class="ai-head__text">
          <h3>AI 地图助手</h3>
          <p>{{ projectName }} · {{ status?.model || 'DeepSeek' }}</p>
        </div>
        <span class="ai-head__tag" :class="{ 'is-off': !status?.configured }">
          {{ status?.configured ? '已连接' : '未配置' }}
        </span>
        <button type="button" class="ai-head__close" aria-label="关闭" @click="visible = false">
          <el-icon><Close /></el-icon>
        </button>
      </header>

      <div class="ai-scroll">
        <el-alert
          v-if="status && !status.configured"
          class="ai-config"
          type="warning"
          :closable="false"
          show-icon
          title="AI 服务尚未配置"
        >
          <p>请在 <code>backend/.env</code> 中设置：</p>
          <pre>DEEPSEEK_API_KEY=sk-你的Key
DEEPSEEK_MODEL=deepseek-chat</pre>
          <p>保存后重启后端服务，刷新页面即可使用。</p>
        </el-alert>

        <div class="ai-chat">
          <div
            v-for="(item, index) in messages"
            :key="index"
            class="ai-msg"
            :class="`is-${item.role}`"
          >
            <span class="ai-msg__role">{{ item.role === 'user' ? '你' : 'AI' }}</span>
            <div class="ai-msg__bubble">{{ item.content }}</div>
          </div>
          <div v-if="sending" class="ai-msg is-assistant">
            <span class="ai-msg__role">AI</span>
            <div class="ai-msg__bubble is-thinking">
              <span class="ai-dot" />
              正在理解需求并调用地图工具…
            </div>
          </div>
        </div>

        <div v-if="messages.length <= 1" class="ai-samples">
          <span class="ai-samples__label">可以这样描述：</span>
          <button
            v-for="sample in samples"
            :key="sample"
            type="button"
            class="ai-sample"
            @click="applySamples(sample)"
          >
            {{ sample }}
          </button>
        </div>

        <section class="ai-ops">
          <div class="ai-ops__head">
            <h4>最近 AI 操作</h4>
            <button type="button" class="ai-ops__refresh" @click="loadOperations">刷新</button>
          </div>
          <div v-if="operations.length" class="ai-ops__list">
            <article v-for="item in operations" :key="item.id" class="ai-op">
              <div class="ai-op__top">
                <span class="ai-op__tool">{{ toolLabels[item.tool_name] || item.tool_name }}</span>
                <span class="ai-op__status" :class="{ 'is-failed': item.status !== 'success' }">
                  {{ item.status === 'success' ? '成功' : '失败' }}
                </span>
                <span class="ai-op__time">{{ formatDateTime(item.created_at) }}</span>
              </div>
              <p>{{ item.result_summary }}</p>
            </article>
          </div>
          <p v-else class="ai-ops__empty">还没有 AI 操作记录。</p>
        </section>
      </div>

      <footer class="ai-compose">
        <el-input
          v-model="input"
          type="textarea"
          :rows="3"
          resize="none"
          maxlength="2000"
          :disabled="!ready"
          placeholder="例如：将北方山脉向西延伸 / 当前地图有多少座湖泊？"
          @keydown.ctrl.enter.prevent="send"
        />
        <div class="ai-compose__foot">
          <span>Ctrl + Enter 发送 · AI 修改需手动保存</span>
          <el-button type="primary" :loading="sending" :disabled="!ready" @click="send">
            发送
          </el-button>
        </div>
      </footer>
    </div>
  </el-drawer>
</template>

<style scoped>
.ai-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--wf-bg-panel, #141920);
}

.ai-head {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 16px 18px;
  border-bottom: 1px solid var(--wf-border);
  background: linear-gradient(180deg, #1a1f29, #151a22);
}

.ai-head__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 34px;
  height: 34px;
  color: #c8c0ff;
  border: 1px solid rgba(109, 92, 255, 0.36);
  border-radius: 9px;
  background: var(--wf-accent-soft);
}

.ai-head__text {
  min-width: 0;
}

.ai-head h3 {
  font-size: 15px;
  font-weight: 650;
}

.ai-head p {
  font-size: 11px;
  color: var(--wf-text-4);
}

.ai-head__tag {
  padding: 2px 8px;
  margin-left: auto;
  font-size: 10px;
  color: #7fd6a5;
  border: 1px solid rgba(74, 201, 130, 0.35);
  border-radius: 999px;
  background: rgba(74, 201, 130, 0.1);
}

.ai-head__tag.is-off {
  color: #d9b168;
  border-color: rgba(232, 179, 74, 0.35);
  background: rgba(232, 179, 74, 0.1);
}

.ai-head__close {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  color: var(--wf-text-3);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
}

.ai-head__close:hover {
  color: var(--wf-text);
  background: var(--wf-hover);
}

.ai-scroll {
  flex: 1;
  padding: 16px 18px;
  overflow-y: auto;
}

.ai-config {
  margin-bottom: 14px;
}

.ai-config p {
  margin: 6px 0;
  font-size: 11.5px;
  line-height: 1.6;
}

.ai-config code,
.ai-config pre {
  font-family: var(--wf-font-mono, monospace);
}

.ai-config pre {
  padding: 8px 10px;
  margin: 6px 0;
  overflow-x: auto;
  font-size: 11px;
  border: 1px solid var(--wf-border);
  border-radius: 6px;
  background: var(--wf-bg-soft);
}

.ai-chat {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ai-msg {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}

.ai-msg.is-user {
  flex-direction: row-reverse;
}

.ai-msg__role {
  display: grid;
  flex: none;
  place-items: center;
  width: 24px;
  height: 24px;
  font-size: 10px;
  color: var(--wf-text-3);
  border: 1px solid var(--wf-border);
  border-radius: 7px;
  background: var(--wf-surface);
}

.ai-msg.is-assistant .ai-msg__role {
  color: #c8c0ff;
  border-color: rgba(109, 92, 255, 0.35);
  background: var(--wf-accent-soft);
}

.ai-msg__bubble {
  max-width: 86%;
  padding: 9px 12px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--wf-text-2);
  white-space: pre-wrap;
  border: 1px solid var(--wf-border);
  border-radius: 9px;
  background: var(--wf-surface);
}

.ai-msg.is-user .ai-msg__bubble {
  color: var(--wf-text);
  border-color: var(--wf-accent-line);
  background: var(--wf-accent-soft);
}

.ai-msg__bubble.is-thinking {
  display: flex;
  gap: 8px;
  align-items: center;
  color: var(--wf-text-3);
}

.ai-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #8a7cff;
  animation: ai-pulse 1s ease-in-out infinite;
}

@keyframes ai-pulse {
  0%,
  100% {
    opacity: 0.35;
  }

  50% {
    opacity: 1;
  }
}

.ai-samples {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px;
  margin-top: 14px;
  border: 1px solid var(--wf-border);
  border-radius: 8px;
  background: var(--wf-bg-soft);
}

.ai-samples__label {
  font-size: 11px;
  color: var(--wf-text-3);
}

.ai-sample {
  padding: 6px 8px;
  font-size: 12px;
  color: var(--wf-text-2);
  text-align: left;
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
}

.ai-sample:hover {
  color: var(--wf-text);
  border-color: var(--wf-border-strong);
  background: var(--wf-hover);
}

.ai-ops {
  padding-top: 16px;
  margin-top: 18px;
  border-top: 1px solid var(--wf-border-soft);
}

.ai-ops__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.ai-ops__head h4 {
  font-size: 12px;
  font-weight: 600;
  color: var(--wf-text-2);
}

.ai-ops__refresh {
  padding: 0;
  font-size: 11px;
  color: var(--wf-text-3);
  cursor: pointer;
  border: 0;
  background: transparent;
}

.ai-ops__refresh:hover {
  color: var(--wf-text);
}

.ai-ops__list {
  display: grid;
  gap: 8px;
}

.ai-op {
  padding: 8px 10px;
  border: 1px solid var(--wf-border-soft);
  border-radius: 7px;
  background: var(--wf-bg-soft);
}

.ai-op__top {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 11px;
  color: var(--wf-text-4);
}

.ai-op__tool {
  color: var(--wf-text-2);
}

.ai-op__status {
  color: #7fd6a5;
}

.ai-op__status.is-failed {
  color: var(--wf-danger);
}

.ai-op__time {
  margin-left: auto;
}

.ai-op p {
  margin-top: 4px;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--wf-text-3);
}

.ai-ops__empty {
  font-size: 11.5px;
  color: var(--wf-text-4);
}

.ai-compose {
  padding: 12px 18px 16px;
  border-top: 1px solid var(--wf-border);
  background: #12171f;
}

.ai-compose__foot {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}

.ai-compose__foot span {
  font-size: 10.5px;
  color: var(--wf-text-4);
}
</style>

<style>
.ai-drawer .el-drawer__body {
  padding: 0;
  overflow: hidden;
}
</style>

