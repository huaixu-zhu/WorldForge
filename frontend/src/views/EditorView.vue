<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import EditorToolbar from '@/components/editor/EditorToolbar.vue'
import ToolPalette from '@/components/editor/ToolPalette.vue'
import MapCanvas from '@/components/editor/MapCanvas.vue'
import InspectorPanel from '@/components/editor/InspectorPanel.vue'
import EditorStatusBar from '@/components/editor/EditorStatusBar.vue'
import AiAssistantDialog from '@/components/editor/AiAssistantDialog.vue'
import { editorStore as store } from '@/stores/editorStore'
import { EDITOR_TOOLS } from '@/constants/tools'

const route = useRoute()
const router = useRouter()

const aiVisible = ref(false)
const loading = ref(true)
const missing = ref(false)
const state = store.state

async function loadProject(projectId) {
  loading.value = true
  missing.value = false
  try {
    await store.loadProject(projectId)
  } catch (error) {
    if (error?.status === 404) {
      missing.value = true
    } else {
      ElMessage.error(`项目加载失败：${error?.message || '请确认后端服务已启动'}`)
      missing.value = true
    }
  } finally {
    loading.value = false
  }
}

watch(
  () => route.params.projectId,
  (projectId) => {
    if (projectId) loadProject(projectId)
  },
  { immediate: true },
)

async function handleBack() {
  if (!store.state.dirty) {
    router.push('/projects')
    return
  }

  try {
    await ElMessageBox.confirm('当前地图存在未保存的修改，离开前是否保存？', '未保存的修改', {
      distinguishCancelAndClose: true,
      confirmButtonText: '保存并离开',
      cancelButtonText: '放弃修改',
      type: 'warning',
    })
  } catch (action) {
    if (action === 'cancel') {
      router.push('/projects')
    }
    return
  }

  try {
    await store.save()
    ElMessage.success('地图已保存')
    router.push('/projects')
  } catch (error) {
    ElMessage.error(`保存失败：${error?.message || '请稍后重试'}`)
  }
}

async function handleRegenerate() {
  try {
    await ElMessageBox.confirm(
      '重新生成会进入地图创建页并可能替换当前地图，未保存的修改将丢失。',
      '重新生成地图',
      {
        confirmButtonText: '前往生成设置',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    return
  }
  router.push({ path: '/create', query: { projectId: route.params.projectId } })
}

const shortcutMap = EDITOR_TOOLS.reduce((map, item) => {
  map[item.shortcut.toLowerCase()] = item.key
  return map
}, {})

function isTypingTarget(target) {
  if (!(target instanceof HTMLElement)) return false
  return ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) || target.isContentEditable
}

async function saveWithToast() {
  if (!store.state.dirty) {
    ElMessage.info('当前没有需要保存的修改')
    return
  }
  try {
    await store.save()
    ElMessage.success('地图已保存')
  } catch (error) {
    ElMessage.error(`保存失败：${error?.message || '请稍后重试'}`)
  }
}

async function onKeydown(event) {
  if (isTypingTarget(event.target)) return

  const key = event.key.toLowerCase()
  const withModifier = event.ctrlKey || event.metaKey

  if (withModifier && key === 'z') {
    event.preventDefault()
    if (event.shiftKey) {
      if (store.redo()) ElMessage.info('已重做上一步编辑')
    } else if (store.undo()) {
      ElMessage.info('已撤销上一步编辑')
    }
    return
  }

  if (withModifier && key === 'y') {
    event.preventDefault()
    if (store.redo()) ElMessage.info('已重做上一步编辑')
    return
  }

  if (withModifier && key === 's') {
    event.preventDefault()
    await saveWithToast()
    return
  }

  if (event.key === 'Escape') {
    store.selectFeature(null)
    return
  }

  if (!withModifier && !event.altKey && shortcutMap[key]) {
    store.setTool(shortcutMap[key])
  }
}

function onBeforeUnload(event) {
  if (!store.state.dirty) return
  event.preventDefault()
  event.returnValue = ''
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('beforeunload', onBeforeUnload)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('beforeunload', onBeforeUnload)
})
</script>

<template>
  <div v-if="loading" class="editor-missing">
    <div class="editor-missing__card">
      <h1>正在加载项目…</h1>
      <p>正在读取项目信息与已保存的地图数据。</p>
    </div>
  </div>

  <div v-else-if="missing" class="editor-missing">
    <div class="editor-missing__card">
      <span class="editor-missing__icon">
        <el-icon :size="22"><WarnTriangleFilled /></el-icon>
      </span>
      <h1>未找到该项目</h1>
      <p>项目可能已被删除，或链接中的项目 ID 不正确。</p>
      <el-button type="primary" @click="router.push('/projects')">返回项目管理</el-button>
    </div>
  </div>

  <div v-else class="editor">
    <EditorToolbar @back="handleBack" @ai="aiVisible = true" />

    <div class="editor__body">
      <ToolPalette />
      <MapCanvas />
      <InspectorPanel @regenerate="handleRegenerate" />
    </div>

    <EditorStatusBar />
    <AiAssistantDialog v-model="aiVisible" :project-name="state.projectName" />
  </div>
</template>

<style scoped>
.editor {
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
  background: var(--wf-bg);
}

.editor__body {
  display: flex;
  flex: 1;
  min-height: 0;
}

.editor-missing {
  display: grid;
  place-items: center;
  height: 100vh;
  background:
    radial-gradient(700px 420px at 50% 0%, rgba(109, 92, 255, 0.12), transparent 65%),
    var(--wf-bg);
}

.editor-missing__card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: center;
  padding: 40px 48px;
  text-align: center;
  border: 1px solid var(--wf-border);
  border-radius: var(--wf-radius-lg);
  background: var(--wf-panel);
  box-shadow: var(--wf-shadow-lg);
}

.editor-missing__icon {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  margin-bottom: 6px;
  color: #e8b34a;
  border: 1px solid rgba(232, 179, 74, 0.3);
  border-radius: 14px;
  background: rgba(232, 179, 74, 0.1);
}

.editor-missing h1 {
  font-size: 20px;
  font-weight: 650;
}

.editor-missing p {
  max-width: 320px;
  font-size: 12.5px;
  color: var(--wf-text-3);
}

.editor-missing .el-button {
  margin-top: 10px;
}

@media (max-width: 1440px) {
  .editor {
    --wf-inspector: 300px;
    --wf-tool-panel: 198px;
    --wf-tool-rail: 72px;
  }
}

@media (max-width: 1180px) {
  .editor {
    --wf-inspector: 278px;
    --wf-tool-panel: 180px;
    --wf-tool-rail: 72px;
  }
}
</style>
