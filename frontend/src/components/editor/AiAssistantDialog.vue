<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  projectName: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const samples = [
  '在东南海岸生成一条河流，并命名为「银湾河」',
  '把北部区域的地形改成山地，并加一座边境城市',
  '把海洋比例调整到 70%，保持同一个随机种子',
]
</script>

<template>
  <el-dialog v-model="visible" width="560px" align-center :show-close="true">
    <template #header>
      <div class="ai-head">
        <span class="ai-head__icon">
          <el-icon :size="17"><MagicStick /></el-icon>
        </span>
        <div>
          <h3>AI 助手</h3>
          <p>{{ projectName }} · 自然语言修改地图</p>
        </div>
        <span class="ai-head__tag">V2.0 规划中</span>
      </div>
    </template>

    <div class="ai-body">
      <p class="ai-desc">
        AI 助手将通过自然语言理解你的地图意图，并转换为结构化的地图参数或编辑指令。
        按照 V1.0 的范围约定，当前版本不包含任何 AI 功能，这里的入口仅作能力占位。
      </p>

      <div class="ai-samples">
        <span class="ai-samples__label">未来可以这样描述：</span>
        <ul>
          <li v-for="sample in samples" :key="sample">{{ sample }}</li>
        </ul>
      </div>

      <div class="ai-input">
        <el-input
          type="textarea"
          :rows="3"
          resize="none"
          disabled
          placeholder="例如：把这个大陆的西侧变成沙漠，并添加两条河流…"
        />
      </div>

      <p class="ai-note">
        在 AI 能力上线前，建议使用左侧地形工具与随机生成参数完成地图创作。
      </p>
    </div>

    <template #footer>
      <el-button type="primary" @click="visible = false">知道了</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.ai-head {
  display: flex;
  gap: 12px;
  align-items: center;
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
  color: #d9b168;
  border: 1px solid rgba(232, 179, 74, 0.35);
  border-radius: 999px;
  background: rgba(232, 179, 74, 0.1);
}

.ai-desc {
  font-size: 12.5px;
  line-height: 1.8;
  color: var(--wf-text-2);
}

.ai-samples {
  padding: 12px 14px;
  margin: 14px 0;
  border: 1px solid var(--wf-border);
  border-radius: 8px;
  background: var(--wf-bg-soft);
}

.ai-samples__label {
  font-size: 11px;
  color: var(--wf-text-3);
}

.ai-samples ul {
  display: grid;
  gap: 6px;
  padding: 0;
  margin: 8px 0 0;
  list-style: none;
}

.ai-samples li {
  position: relative;
  padding-left: 14px;
  font-size: 12px;
  color: var(--wf-text-2);
}

.ai-samples li::before {
  position: absolute;
  top: 8px;
  left: 2px;
  width: 4px;
  height: 4px;
  content: '';
  border-radius: 50%;
  background: var(--wf-accent-strong);
}

.ai-note {
  margin-top: 12px;
  font-size: 11px;
  line-height: 1.65;
  color: var(--wf-text-4);
}
</style>
