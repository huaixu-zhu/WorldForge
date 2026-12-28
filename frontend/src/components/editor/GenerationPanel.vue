<script setup>
import { computed } from 'vue'
import { editorStore as store } from '@/stores/editorStore'
import { GENERATION_FIELDS, formatParamValue } from '@/constants/generation'

const emit = defineEmits(['regenerate'])

const state = store.state

const modeLabel = computed(() => {
  if (state.mode === 'random') return '随机生成'
  if (state.mode === 'imported') return '天地图导入'
  return '空白底图'
})

const params = computed(() =>
  GENERATION_FIELDS.map((field) => {
    const raw = state.params?.[field.key]
    const value = raw ?? field.min
    return {
      ...field,
      display: formatParamValue(field, value),
      ratio: Math.round(((value - field.min) / (field.max - field.min)) * 100),
    }
  }),
)
</script>

<template>
  <div class="params">
    <section class="section">
      <div class="section__head">
        <h4>生成元信息</h4>
        <span class="tag">只读</span>
      </div>
      <dl class="kv">
        <div>
          <dt>生成方式</dt>
          <dd>{{ modeLabel }}</dd>
        </div>
        <div>
          <dt>随机种子</dt>
          <dd class="wf-mono">{{ state.seed ?? '—' }}</dd>
        </div>
        <div>
          <dt>生成算法</dt>
          <dd class="wf-mono">generator 1.0</dd>
        </div>
        <div>
          <dt>数据版本</dt>
          <dd class="wf-mono">schema 1.0</dd>
        </div>
        <div>
          <dt>地图尺寸</dt>
          <dd class="wf-mono">{{ state.width }} × {{ state.height }}</dd>
        </div>
      </dl>
    </section>

    <section class="section">
      <div class="section__head">
        <h4>随机生成参数</h4>
        <span class="tag">可复现</span>
      </div>

      <div class="param-list">
        <div v-for="param in params" :key="param.key" class="param">
          <div class="param__head">
            <span>{{ param.label }}</span>
            <b class="wf-mono">{{ param.display }}</b>
          </div>
          <div class="param__bar">
            <span :style="{ width: `${param.ratio}%` }" />
          </div>
        </div>
      </div>

      <p class="note">
        参数在生成时写入地图文档。若要调整地形走向，请重新生成；手工编辑不会改变这里记录的参数。
      </p>

      <el-button class="regenerate" size="small" @click="emit('regenerate')">
        <el-icon><MagicStick /></el-icon>
        重新生成地图
      </el-button>
    </section>
  </div>
</template>

<style scoped>
.section {
  padding: 14px 0;
  border-bottom: 1px solid var(--wf-border-soft);
}

.section:last-child {
  border-bottom: 0;
}

.section__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.section__head h4 {
  font-size: 12px;
  font-weight: 600;
  color: var(--wf-text-2);
}

.tag {
  padding: 1px 6px;
  font-size: 9.5px;
  color: var(--wf-text-4);
  border: 1px solid var(--wf-border);
  border-radius: 4px;
}

.kv {
  display: grid;
  gap: 8px;
  padding: 0;
  margin: 0;
}

.kv div {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
}

.kv dt {
  color: var(--wf-text-3);
}

.kv dd {
  margin: 0;
  color: var(--wf-text-2);
}

.param-list {
  display: grid;
  gap: 11px;
}

.param__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  color: var(--wf-text-2);
}

.param__head b {
  font-weight: 500;
  color: #c3bbff;
}

.param__bar {
  height: 3px;
  margin-top: 5px;
  overflow: hidden;
  border-radius: 999px;
  background: #242c39;
}

.param__bar span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #6d5cff, #3f8cff);
}

.note {
  margin-top: 12px;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--wf-text-4);
}

.regenerate {
  width: 100%;
  margin-top: 12px;
}
</style>
