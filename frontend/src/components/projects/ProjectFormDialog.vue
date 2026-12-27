<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { MAP_LIMITS, SIZE_PRESETS, totalCells, validateMapSize } from '@/constants/generation'
import { formatNumber } from '@/utils/format'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  mode: { type: String, default: 'create' },
  project: { type: Object, default: null },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'submit'])

const formRef = ref(null)
const form = reactive({
  name: '',
  description: '',
  width: 256,
  height: 256,
})

const isEdit = computed(() => props.mode === 'edit')

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const cellCount = computed(() => totalCells(Number(form.width), Number(form.height)))
const sizeError = computed(() => validateMapSize(Number(form.width), Number(form.height)))
const cellRatio = computed(() => Math.min(100, Math.round((cellCount.value / MAP_LIMITS.maxCells) * 100)))

const rules = {
  name: [
    { required: true, message: '请输入项目名称', trigger: 'blur' },
    { min: 1, max: 80, message: '项目名称需为 1–80 个字符', trigger: 'blur' },
  ],
  description: [{ max: 500, message: '项目简介最多 500 个字符', trigger: 'blur' }],
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return
    form.name = props.project?.name ?? ''
    form.description = props.project?.description ?? ''
    form.width = props.project?.width ?? 256
    form.height = props.project?.height ?? 256
    formRef.value?.clearValidate()
  },
)

function applyPreset(preset) {
  form.width = preset.width
  form.height = preset.height
}

async function handleSubmit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  if (!isEdit.value && sizeError.value) {
    ElMessage.warning(sizeError.value)
    return
  }

  emit('submit', {
    name: form.name.trim(),
    description: form.description.trim(),
    width: Number(form.width),
    height: Number(form.height),
  })
}
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="isEdit ? '编辑项目信息' : '新建地图项目'"
    width="520px"
    align-center
    :close-on-click-modal="false"
  >
    <el-form ref="formRef" :model="form" :rules="rules" label-position="top" class="project-form">
      <el-form-item label="项目名称" prop="name">
        <el-input
          v-model="form.name"
          maxlength="80"
          show-word-limit
          placeholder="例如：北境大陆"
        />
      </el-form-item>

      <el-form-item label="项目简介" prop="description">
        <el-input
          v-model="form.description"
          type="textarea"
          :rows="3"
          maxlength="500"
          show-word-limit
          resize="none"
          placeholder="记录这个世界的主要设定，方便之后回忆起它的用途"
        />
      </el-form-item>

      <template v-if="!isEdit">
        <el-form-item label="地图尺寸（格）">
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
          </div>
        </el-form-item>

        <div class="size-presets">
          <button
            v-for="preset in SIZE_PRESETS"
            :key="preset.label"
            type="button"
            class="size-preset"
            :class="{ 'size-preset--active': form.width === preset.width && form.height === preset.height }"
            @click="applyPreset(preset)"
          >
            <strong>{{ preset.width }} × {{ preset.height }}</strong>
            <span>{{ preset.hint }}</span>
          </button>
        </div>

        <div class="size-summary" :class="{ 'size-summary--error': !!sizeError }">
          <div class="size-summary__line">
            <span>{{ sizeError || `总计 ${formatNumber(cellCount)} 格` }}</span>
            <span class="wf-mono">上限 {{ formatNumber(MAP_LIMITS.maxCells) }}</span>
          </div>
          <div class="size-summary__bar">
            <span :style="{ width: `${cellRatio}%` }" />
          </div>
        </div>
      </template>
    </el-form>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="loading" @click="handleSubmit">
        {{ isEdit ? '保存修改' : '创建并配置生成' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.project-form :deep(.el-form-item__label) {
  padding-bottom: 6px;
  font-size: 12.5px;
  color: var(--wf-text-2);
}

.size-inputs {
  display: flex;
  gap: 10px;
  align-items: center;
  width: 100%;
}

.size-inputs :deep(.el-input-number) {
  flex: 1;
}

.size-inputs__times {
  color: var(--wf-text-4);
}

.size-presets {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 14px;
}

.size-preset {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 9px 12px;
  text-align: left;
  cursor: pointer;
  border: 1px solid var(--wf-border);
  border-radius: 8px;
  background: var(--wf-surface);
  transition: border-color 0.15s ease, background 0.15s ease;
}

.size-preset strong {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--wf-text);
}

.size-preset span {
  font-size: 11px;
  color: var(--wf-text-3);
}

.size-preset:hover {
  border-color: var(--wf-border-strong);
}

.size-preset--active {
  border-color: var(--wf-accent-line);
  background: var(--wf-accent-soft);
}

.size-preset--active strong {
  color: #c3bbff;
}

.size-summary {
  padding: 10px 12px;
  border: 1px solid var(--wf-border-soft);
  border-radius: 8px;
  background: var(--wf-bg-soft);
}

.size-summary__line {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--wf-text-3);
}

.size-summary__bar {
  height: 3px;
  margin-top: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: #232b38;
}

.size-summary__bar span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #6d5cff, #3f8cff);
  transition: width 0.2s ease;
}

.size-summary--error {
  border-color: rgba(239, 95, 122, 0.4);
}

.size-summary--error .size-summary__line {
  color: var(--wf-danger);
}
</style>
