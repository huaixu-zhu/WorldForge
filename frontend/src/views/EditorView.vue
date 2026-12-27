<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import EditorToolbar from '@/components/editor/EditorToolbar.vue'
import ToolPalette from '@/components/editor/ToolPalette.vue'
import MapCanvas from '@/components/editor/MapCanvas.vue'
import InspectorPanel from '@/components/editor/InspectorPanel.vue'
import EditorStatusBar from '@/components/editor/EditorStatusBar.vue'
import AiAssistantDialog from '@/components/editor/AiAssistantDialog.vue'
import { projectStore } from '@/stores/projectStore'
import { editorStore as store } from '@/stores/editorStore'
import { EDITOR_TOOLS, TOOL_MAP } from '@/constants/tools'

const route = useRoute()
const router = useRouter()

const aiVisible = ref(false)
const project = computed(() => projectStore.getProject(route.params.projectId))

watch(
  () => project.value,
  (value) => {
    if (value) store.load(value)
  },
  { immediate: true },
)

watch(
  () => route.params.projectId,
  () => {
    if (project.value) store.load(project.value)
  },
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
    await store.save()
    ElMessage.success('地图已保存')
    router.push('/projects')
  } catch (action) {
    if (action === 'cancel') {
      router.push('/projects')
    }
  }
}

function handlePaint({ x, y, tool }) {
  const meta = TOOL_MAP[tool]
  store.recordEdit(`${meta?.label ?? '地形'} 绘制 (${x}, ${y})`)
}

function handlePlaceMarker({ x, y }) {
  const feature = store.addMarker(x, y)
  ElMessage({
    type: 'success',
    message: `已在 (${x}, ${y}) 放置「${feature.name}」`,
    duration: 1600,
    grouping: true,
  })
}

function findFeatureAt(x, y) {
  const threshold = Math.max(4, Math.round(store.state.width / 64))
  for (const feature of store.state.features) {
    const coordinates = feature.geometry?.coordinates ?? []
    for (const point of coordinates) {
      if (Math.hypot(point[0] - x, point[1] - y) <= threshold) {
        return feature
      }
    }
  }
  return null
}

function handleSelectAt({ x, y }) {
  const feature = findFeatureAt(x, y)
  if (!feature) {
    ElMessage({ type: 'info', message: '此处没有可选择的要素，试试点击河流或城市标记', duration: 1600, grouping: true })
    return
  }
  store.selectFeature(feature.id)
  ElMessage({ type: 'success', message: `已选中要素「${feature.name}」`, duration: 1400, grouping: true })
}

function handleRiverClick() {
  ElMessage({ type: 'info', message: '河流绘制将在 P1 版本提供', duration: 1600, grouping: true })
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
  await store.save()
  ElMessage.success('地图已保存')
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
  <div v-if="project" class="editor">
    <EditorToolbar @back="handleBack" @ai="aiVisible = true" />

    <div class="editor__body">
      <ToolPalette />
      <MapCanvas
        :hue="project.hue"
        @paint="handlePaint"
        @place-marker="handlePlaceMarker"
        @select-at="handleSelectAt"
        @river-click="handleRiverClick"
      />
      <InspectorPanel @regenerate="handleRegenerate" />
    </div>

    <EditorStatusBar />
    <AiAssistantDialog v-model="aiVisible" :project-name="store.state.projectName" />
  </div>

  <div v-else class="editor-missing">
    <div class="editor-missing__card">
      <span class="editor-missing__icon">
        <el-icon :size="22"><WarnTriangleFilled /></el-icon>
      </span>
      <h1>未找到该项目</h1>
      <p>项目可能已被删除，或链接中的项目 ID 不正确。</p>
      <el-button type="primary" @click="router.push('/projects')">返回项目管理</el-button>
    </div>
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
    --wf-tool-rail: 64px;
  }
}
</style>
