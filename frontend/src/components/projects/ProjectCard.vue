<script setup>
import { computed } from 'vue'
import MapPreview from '@/components/common/MapPreview.vue'
import { formatNumber, formatRelative } from '@/utils/format'

const props = defineProps({
  project: { type: Object, required: true },
})

const emit = defineEmits(['open', 'edit', 'remove', 'generate'])

const cellCount = computed(() => formatNumber(props.project.width * props.project.height))
const generated = computed(() => props.project.mode === 'random')

function handleCommand(command) {
  emit(command)
}
</script>

<template>
  <article class="project-card">
    <button type="button" class="project-card__thumb" @click="emit('open')">
      <MapPreview
        :width="project.width"
        :height="project.height"
        :hue="project.hue"
        :faded="!generated"
      />
      <span class="project-card__state" :class="{ 'is-blank': !generated }">
        {{ generated ? '已生成地形' : '空白底图' }}
      </span>
      <span class="project-card__overlay">
        <el-icon><EditPen /></el-icon>
        打开编辑器
      </span>
    </button>

    <div class="project-card__body">
      <div class="project-card__head">
        <h3 :title="project.name">{{ project.name }}</h3>
        <el-dropdown trigger="click" placement="bottom-end" @command="handleCommand">
          <button type="button" class="project-card__more" aria-label="更多操作">
            <el-icon><MoreFilled /></el-icon>
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="open">
                <el-icon><EditPen /></el-icon>打开编辑器
              </el-dropdown-item>
              <el-dropdown-item command="generate">
                <el-icon><MagicStick /></el-icon>生成设置
              </el-dropdown-item>
              <el-dropdown-item command="edit">
                <el-icon><Setting /></el-icon>重命名
              </el-dropdown-item>
              <el-dropdown-item command="remove" divided>
                <span class="is-danger"><el-icon><Delete /></el-icon>删除项目</span>
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>

      <p class="project-card__desc">{{ project.description || '暂无项目简介' }}</p>

      <div class="project-card__meta">
        <span class="wf-mono">{{ project.width }} × {{ project.height }}</span>
        <i />
        <span class="wf-mono">{{ cellCount }} 格</span>
        <i />
        <span>{{ formatRelative(project.updatedAt) }}更新</span>
      </div>

      <div class="project-card__actions">
        <el-button size="small" @click="emit('open')">打开地图</el-button>
        <el-button size="small" text @click="emit('generate')">生成设置</el-button>
      </div>
    </div>
  </article>
</template>

<style scoped>
.project-card {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--wf-border);
  border-radius: var(--wf-radius);
  background: linear-gradient(180deg, #171c24, #13171e);
  transition: border-color 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease;
}

.project-card:hover {
  border-color: var(--wf-border-strong);
  transform: translateY(-2px);
  box-shadow: 0 14px 34px rgba(0, 0, 0, 0.32);
}

.project-card__thumb {
  position: relative;
  display: block;
  width: 100%;
  padding: 0;
  cursor: pointer;
  border: 0;
  border-bottom: 1px solid var(--wf-border-soft);
  background: #0d1319;
  aspect-ratio: 16 / 9;
}

.project-card__thumb :deep(.map-preview) {
  height: 100%;
  aspect-ratio: auto !important;
  border-radius: 0;
}

.project-card__state {
  position: absolute;
  top: 10px;
  left: 10px;
  padding: 2px 8px;
  font-size: 10.5px;
  color: #c9c2ff;
  border: 1px solid rgba(109, 92, 255, 0.42);
  border-radius: 999px;
  background: rgba(18, 16, 34, 0.78);
  backdrop-filter: blur(6px);
}

.project-card__state.is-blank {
  color: var(--wf-text-2);
  border-color: var(--wf-border-strong);
  background: rgba(14, 17, 23, 0.8);
}

.project-card__overlay {
  position: absolute;
  inset: 0;
  display: flex;
  gap: 6px;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: #ded9ff;
  background: rgba(12, 14, 22, 0.52);
  opacity: 0;
  transition: opacity 0.18s ease;
}

.project-card__thumb:hover .project-card__overlay {
  opacity: 1;
}

.project-card__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 8px;
  padding: 14px 16px 16px;
}

.project-card__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.project-card__head h3 {
  overflow: hidden;
  font-size: 14.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.project-card__more {
  display: grid;
  flex: none;
  place-items: center;
  width: 24px;
  height: 24px;
  color: var(--wf-text-3);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  transition: color 0.15s ease, background 0.15s ease;
}

.project-card__more:hover {
  color: var(--wf-text);
  background: var(--wf-hover);
}

.project-card__desc {
  display: -webkit-box;
  min-height: 38px;
  overflow: hidden;
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--wf-text-3);
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.project-card__meta {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 11px;
  color: var(--wf-text-4);
}

.project-card__meta i {
  width: 2px;
  height: 2px;
  border-radius: 50%;
  background: currentColor;
}

.project-card__actions {
  display: flex;
  gap: 8px;
  padding-top: 10px;
  margin-top: auto;
  border-top: 1px solid var(--wf-border-soft);
}

.is-danger {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  color: var(--wf-danger);
}
</style>
