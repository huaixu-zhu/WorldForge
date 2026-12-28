<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { editorStore as store } from '@/stores/editorStore'
import { exportMapFile } from '@/services/mapService'
import { exportMapPng } from '@/map/exportImage'
import { downloadBlob } from '@/utils/download'
import { sanitizeFileName } from '@/utils/format'

const emit = defineEmits(['back', 'ai'])

const state = store.state
const exporting = ref(false)

async function handleSave() {
  if (!state.dirty) {
    ElMessage.info('当前没有需要保存的修改')
    return
  }
  try {
    await store.save()
    ElMessage.success(`「${state.projectName}」已保存`)
  } catch (error) {
    ElMessage.error(`保存失败：${error?.message || '请稍后重试'}`)
  }
}

function handleUndo() {
  if (!store.undo()) {
    ElMessage.warning('已经回到最早的历史记录')
    return
  }
  ElMessage.info('已撤销上一步编辑')
}

function handleRedo() {
  if (!store.redo()) {
    ElMessage.warning('没有可重做的编辑')
    return
  }
  ElMessage.info('已重做上一步编辑')
}

async function handleExport(command) {
  if (exporting.value) return
  if (!state.document) {
    ElMessage.warning('地图尚未加载完成，无法导出')
    return
  }

  const fileName = sanitizeFileName(state.projectName)
  const labels = { png: 'PNG', json: 'JSON', svg: 'SVG', geojson: 'GeoJSON' }
  exporting.value = true

  try {
    if (command === 'png') {
      const snapshot = store.buildDocumentSnapshot()
      const blob = await exportMapPng(snapshot, state.layers)
      downloadBlob(blob, `${fileName}.png`)
    } else {
      const payload = await store.documentPayload()
      const { blob, filename } = await exportMapFile(state.mapId, command, payload)
      downloadBlob(blob, filename || `${fileName}.${command}`)
    }
    ElMessage.success(`已导出 ${labels[command] || command} · ${fileName}`)
  } catch (error) {
    console.error('[WorldForge] 地图导出失败', error)
    ElMessage.error(`导出失败：${error?.message || '请稍后重试'}`)
  } finally {
    exporting.value = false
  }
}
</script>

<template>
  <header class="editor-bar">
    <div class="editor-bar__left">
      <el-tooltip content="返回项目管理" placement="bottom">
        <button type="button" class="icon-btn" aria-label="返回项目管理" @click="emit('back')">
          <el-icon><ArrowLeft /></el-icon>
        </button>
      </el-tooltip>
      <div class="editor-bar__title">
        <div class="editor-bar__name-row">
          <span class="editor-bar__name">{{ state.projectName }}</span>
          <span class="status-pill" :class="`is-${store.statusTone.value}`">
            <i />
            {{ store.statusLabel.value }}
          </span>
        </div>
        <span class="editor-bar__sub">
          地图编辑器 · <span class="wf-mono">{{ state.width }} × {{ state.height }}</span>
        </span>
      </div>
    </div>

    <div class="editor-bar__center">
      <button
        type="button"
        class="text-btn"
        :disabled="!store.canUndo.value"
        @click="handleUndo"
      >
        <el-icon><RefreshLeft /></el-icon>
        撤销
      </button>
      <button
        type="button"
        class="text-btn"
        :disabled="!store.canRedo.value"
        @click="handleRedo"
      >
        <el-icon><RefreshRight /></el-icon>
        重做
      </button>
      <span class="editor-bar__sep" />
      <el-button type="primary" :loading="state.saving" @click="handleSave">
        <el-icon v-if="!state.saving" class="bar-icon"><Check /></el-icon>
        保存
      </el-button>
    </div>

    <div class="editor-bar__right">
      <el-tooltip content="用自然语言生成、修改或查询地图" placement="bottom">
        <el-button class="ai-btn" @click="emit('ai')">
          <el-icon class="bar-icon"><MagicStick /></el-icon>
          AI 助手
        </el-button>
      </el-tooltip>

      <el-dropdown trigger="click" placement="bottom-end" :disabled="exporting" @command="handleExport">
        <el-button :loading="exporting">
          <el-icon class="bar-icon"><Download /></el-icon>
          导出
          <el-icon class="el-icon--right"><ArrowDown /></el-icon>
        </el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="png">
              <el-icon><Picture /></el-icon>
              导出 PNG 地图
            </el-dropdown-item>
            <el-dropdown-item command="json">
              <el-icon><Document /></el-icon>
              导出 JSON 完整数据
            </el-dropdown-item>
            <el-dropdown-item command="svg">
              <el-icon><Share /></el-icon>
              导出 SVG 矢量地图
            </el-dropdown-item>
            <el-dropdown-item command="geojson">
              <el-icon><Location /></el-icon>
              导出 GeoJSON 要素
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </header>
</template>

<style scoped>
.editor-bar {
  display: flex;
  gap: 20px;
  align-items: center;
  justify-content: space-between;
  height: var(--wf-editor-header);
  padding: 0 14px;
  border-bottom: 1px solid var(--wf-border);
  background: linear-gradient(180deg, #181d26, #131820);
}

.editor-bar__left {
  display: flex;
  gap: 12px;
  align-items: center;
  min-width: 0;
}

.icon-btn {
  display: grid;
  flex: none;
  place-items: center;
  width: 30px;
  height: 30px;
  color: var(--wf-text-2);
  cursor: pointer;
  border: 1px solid var(--wf-border);
  border-radius: 7px;
  background: var(--wf-surface);
  transition: all 0.15s ease;
}

.icon-btn:hover {
  color: var(--wf-text);
  border-color: var(--wf-border-strong);
  background: var(--wf-hover);
}

.editor-bar__title {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.editor-bar__name-row {
  display: flex;
  gap: 8px;
  align-items: center;
  min-width: 0;
}

.editor-bar__name {
  max-width: 240px;
  overflow: hidden;
  font-size: 13.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.editor-bar__sub {
  font-size: 10.5px;
  color: var(--wf-text-4);
}

.status-pill {
  display: inline-flex;
  flex: none;
  gap: 5px;
  align-items: center;
  padding: 1px 7px;
  font-size: 10.5px;
  border: 1px solid var(--wf-border);
  border-radius: 999px;
  color: var(--wf-text-3);
}

.status-pill i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--wf-success);
}

.status-pill.is-dirty {
  color: #e6bf74;
  border-color: rgba(232, 179, 74, 0.35);
  background: rgba(232, 179, 74, 0.08);
}

.status-pill.is-dirty i {
  background: var(--wf-warning);
}

.status-pill.is-saving {
  color: #9db8ff;
  border-color: rgba(63, 140, 255, 0.35);
  background: rgba(63, 140, 255, 0.1);
}

.status-pill.is-saving i {
  background: var(--wf-blue);
  animation: pulse 1s ease-in-out infinite;
}

@keyframes pulse {
  50% {
    opacity: 0.25;
  }
}

.editor-bar__center {
  display: flex;
  gap: 6px;
  align-items: center;
}

.text-btn {
  display: inline-flex;
  gap: 5px;
  align-items: center;
  height: 30px;
  padding: 0 10px;
  font-size: 12.5px;
  color: var(--wf-text-2);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 7px;
  background: transparent;
  transition: all 0.15s ease;
}

.text-btn:hover:not(:disabled) {
  color: var(--wf-text);
  border-color: var(--wf-border);
  background: var(--wf-hover);
}

.text-btn:disabled {
  color: var(--wf-text-4);
  cursor: not-allowed;
}

.editor-bar__sep {
  width: 1px;
  height: 18px;
  margin: 0 4px;
  background: var(--wf-border);
}

.bar-icon {
  margin-right: 4px;
}

.editor-bar__right {
  display: flex;
  gap: 8px;
  align-items: center;
}
</style>
