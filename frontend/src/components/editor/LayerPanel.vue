<script setup>
import { computed } from 'vue'
import { editorStore as store } from '@/stores/editorStore'

const state = store.state

const TYPE_LABEL = {
  terrain: '栅格地形',
  water: '水域与线要素',
  ecology: '生态覆盖',
  annotation: '标注与标记',
}

const visibleCount = computed(() => state.layers.filter((layer) => layer.visible).length)
</script>

<template>
  <div class="layers">
    <section class="section">
      <div class="section__head">
        <h4>图层</h4>
        <span class="tag">{{ visibleCount }} / {{ state.layers.length }} 可见</span>
      </div>

      <div class="layer-list">
        <div
          v-for="layer in state.layers"
          :key="layer.id"
          class="layer"
          :class="{
            'layer--active': state.activeLayerId === layer.id,
            'layer--hidden': !layer.visible,
          }"
        >
          <div class="layer__head">
            <button type="button" class="layer__pick" @click="store.setActiveLayer(layer.id)">
              <span class="layer__dot" :class="`is-${layer.type}`" />
              <span class="layer__text">
                <strong>{{ layer.name }}</strong>
                <em>{{ TYPE_LABEL[layer.type] || layer.type }}</em>
              </span>
            </button>
            <div class="layer__actions">
              <el-tooltip :content="layer.visible ? '隐藏图层' : '显示图层'" placement="top">
                <button
                  type="button"
                  class="layer__btn"
                  :class="{ 'layer__btn--on': layer.visible }"
                  @click="store.toggleLayerVisibility(layer.id)"
                >
                  <el-icon>
                    <View v-if="layer.visible" />
                    <Hide v-else />
                  </el-icon>
                </button>
              </el-tooltip>
              <el-tooltip :content="layer.locked ? '解锁图层' : '锁定图层'" placement="top">
                <button
                  type="button"
                  class="layer__btn"
                  :class="{ 'layer__btn--on': layer.locked }"
                  @click="store.toggleLayerLock(layer.id)"
                >
                  <el-icon>
                    <Lock v-if="layer.locked" />
                    <Unlock v-else />
                  </el-icon>
                </button>
              </el-tooltip>
            </div>
          </div>

          <div v-if="state.activeLayerId === layer.id" class="layer__opacity">
            <span>不透明度</span>
            <el-slider
              :model-value="Math.round(layer.opacity * 100)"
              :min="0"
              :max="100"
              :show-tooltip="false"
              @input="(value) => store.setLayerOpacity(layer.id, value / 100)"
            />
            <em class="wf-mono">{{ Math.round(layer.opacity * 100) }}%</em>
          </div>
        </div>
      </div>
    </section>

    <section class="section section--note">
      <p class="note">
        隐藏图层不会删除底层数据；图层配置随项目一起保存。点击图层可设为当前编辑层。
        层排序与自定义图层将在后续版本开放。
      </p>
    </section>
  </div>
</template>

<style scoped>
.section {
  padding: 14px 0;
}

.section--note {
  padding-top: 4px;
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

.layer-list {
  display: grid;
  gap: 4px;
}

.layer {
  padding: 6px 6px 6px 8px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.015);
  transition: all 0.15s ease;
}

.layer--active {
  border-color: rgba(109, 92, 255, 0.35);
  background: rgba(109, 92, 255, 0.09);
}

.layer--hidden .layer__text strong {
  color: var(--wf-text-4);
}

.layer__head {
  display: flex;
  gap: 6px;
  align-items: center;
}

.layer__pick {
  display: flex;
  flex: 1;
  gap: 9px;
  align-items: center;
  padding: 2px 0;
  text-align: left;
  cursor: pointer;
  border: 0;
  background: transparent;
}

.layer__dot {
  flex: none;
  width: 10px;
  height: 10px;
  border-radius: 3px;
  box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.35);
}

.layer__dot.is-terrain {
  background: linear-gradient(140deg, #6f8a5c, #8d857a);
}

.layer__dot.is-water {
  background: linear-gradient(140deg, #2c7296, #1f4f70);
}

.layer__dot.is-ecology {
  background: linear-gradient(140deg, #35624a, #8fa95f);
}

.layer__dot.is-annotation {
  background: linear-gradient(140deg, #c2a76a, #6b7488);
}

.layer__text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.layer__text strong {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--wf-text);
}

.layer__text em {
  font-size: 9.5px;
  font-style: normal;
  color: var(--wf-text-4);
}

.layer__actions {
  display: flex;
  flex: none;
  gap: 2px;
}

.layer__btn {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  font-size: 12px;
  color: var(--wf-text-4);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 5px;
  background: transparent;
  transition: all 0.15s ease;
}

.layer__btn:hover {
  color: var(--wf-text-2);
  background: var(--wf-hover);
}

.layer__btn--on {
  color: var(--wf-text-2);
}

.layer__opacity {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 4px 2px 0;
  font-size: 10px;
  color: var(--wf-text-3);
}

.layer__opacity :deep(.el-slider) {
  --el-slider-height: 3px;
  --el-slider-button-size: 10px;
  --el-slider-button-wrapper-size: 20px;
  flex: 1;
}

.layer__opacity em {
  flex: none;
  width: 30px;
  font-style: normal;
  text-align: right;
  color: var(--wf-text-2);
}

.note {
  font-size: 10.5px;
  line-height: 1.7;
  color: var(--wf-text-4);
}
</style>
