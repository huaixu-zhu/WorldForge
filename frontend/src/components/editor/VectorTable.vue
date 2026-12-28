<script setup>
import { computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { editorStore as store } from '@/stores/editorStore'
import { featureArea } from '@/map/geometry'

const state = store.state
const rows = computed(() => store.regionFeatures.value)
const fields = computed(() => store.vectorFieldKeys.value)
const selectedId = computed(() => state.selectedFeatureId)

function areaText(feature) {
  const area = featureArea(feature)
  return area > 0 ? `${area.toFixed(1)} 格²` : '—'
}

function vertexCount(feature) {
  const ring = feature.geometry?.coordinates?.[0] ?? []
  return Math.max(0, ring.length - 1)
}

async function handleAddField() {
  try {
    const { value } = await ElMessageBox.prompt(
      '新增的字段会写入全部矢量区域，可在表格中逐条填写。',
      '新增属性字段',
      {
        confirmButtonText: '创建字段',
        cancelButtonText: '取消',
        inputPlaceholder: '例如：人口、归属势力、资源类型',
        inputValidator: (input) => {
          const name = String(input || '').trim()
          if (!name) return '字段名不能为空'
          if (name.length > 24) return '字段名不能超过 24 个字符'
          return true
        },
      },
    )
    if (!store.addVectorField(value)) {
      ElMessage.warning('字段已存在，或当前还没有可编辑的矢量区域')
    }
  } catch {
    // 用户取消
  }
}

async function handleDeleteField(name) {
  try {
    await ElMessageBox.confirm(
      `删除字段「${name}」会同时移除所有区域中的该属性，且可被撤销。`,
      '删除属性字段',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }
  store.deleteVectorField(name)
}

async function handleRemove(feature) {
  try {
    await ElMessageBox.confirm(`确定删除矢量区域「${feature.name}」吗？`, '删除矢量区域', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  store.removeFeature(feature.id)
}
</script>

<template>
  <section class="vector-table">
    <div class="vector-table__head">
      <div>
        <h4>矢量属性表</h4>
        <p>类似 SHP 的属性表，可逐字段编辑并随地图一起保存。</p>
      </div>
      <el-button size="small" :disabled="!rows.length" @click="handleAddField">
        新增字段
      </el-button>
    </div>

    <div v-if="!rows.length" class="empty-tip">
      <p>还没有自定义矢量区域。选择左侧「自定义矢量」工具，在地图上绘制矩形、圆形、多边形或自由区域。</p>
    </div>

    <div v-else class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th class="col-name">名称</th>
            <th class="col-geom">几何</th>
            <th class="col-area">面积</th>
            <th v-for="field in fields" :key="field" class="col-field">
              <span>{{ field }}</span>
              <button
                type="button"
                class="field-remove"
                title="删除该字段"
                @click.stop="handleDeleteField(field)"
              >
                ×
              </button>
            </th>
            <th class="col-action" />
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in rows"
            :key="row.id"
            :class="{ 'is-selected': selectedId === row.id }"
            @click="store.selectFeature(row.id)"
          >
            <td class="col-name">
              <input
                class="cell-input"
                :value="row.name"
                @change="(event) => store.renameFeature(row.id, event.target.value)"
              />
            </td>
            <td class="col-geom">
              <span class="geom-badge">{{ vertexCount(row) }} 顶点</span>
            </td>
            <td class="col-area wf-mono">{{ areaText(row) }}</td>
            <td v-for="field in fields" :key="field" class="col-field">
              <input
                class="cell-input"
                :value="row.properties?.[field] ?? ''"
                @change="(event) => store.setFeatureProperty(row.id, field, event.target.value)"
              />
            </td>
            <td class="col-action">
              <button type="button" class="row-remove" title="删除该区域" @click.stop="handleRemove(row)">
                <el-icon><Delete /></el-icon>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <p class="vector-table__note">
      名称、内置字段（类型 / 填充 / 颜色）在右侧「属性」标签中编辑；此处字段适用于全部矢量区域。
    </p>
  </section>
</template>

<style scoped>
.vector-table {
  padding: 12px 0 4px;
}

.vector-table__head {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 10px;
}

.vector-table__head h4 {
  font-size: 12px;
  font-weight: 600;
  color: var(--wf-text-2);
}

.vector-table__head p {
  margin-top: 3px;
  font-size: 10px;
  line-height: 1.5;
  color: var(--wf-text-4);
}

.table-wrap {
  overflow-x: auto;
  border: 1px solid var(--wf-border);
  border-radius: 8px;
}

.data-table {
  width: 100%;
  min-width: 100%;
  border-collapse: collapse;
  font-size: 10.5px;
}

.data-table th,
.data-table td {
  padding: 4px 5px;
  text-align: left;
  border-bottom: 1px solid var(--wf-border-soft);
}

.data-table th {
  position: sticky;
  top: 0;
  font-weight: 500;
  color: var(--wf-text-3);
  white-space: nowrap;
  background: #141920;
}

.data-table tr:last-child td {
  border-bottom: 0;
}

.data-table tbody tr {
  cursor: pointer;
}

.data-table tbody tr:hover {
  background: var(--wf-hover);
}

.data-table tbody tr.is-selected {
  background: var(--wf-accent-soft);
}

.col-name {
  min-width: 96px;
}

.col-geom,
.col-area {
  white-space: nowrap;
}

.col-field {
  min-width: 84px;
}

.col-action {
  width: 26px;
}

.cell-input {
  width: 100%;
  padding: 3px 4px;
  font-family: inherit;
  font-size: 10.5px;
  color: var(--wf-text);
  border: 1px solid transparent;
  border-radius: 4px;
  outline: none;
  background: transparent;
}

.cell-input:hover {
  border-color: var(--wf-border);
}

.cell-input:focus {
  border-color: rgba(109, 92, 255, 0.55);
  background: #10141a;
}

.geom-badge {
  padding: 1px 5px;
  font-size: 9.5px;
  color: var(--wf-text-3);
  border: 1px solid var(--wf-border);
  border-radius: 4px;
  white-space: nowrap;
}

.field-remove {
  padding: 0 0 0 4px;
  margin-left: 3px;
  font-size: 11px;
  color: var(--wf-text-4);
  cursor: pointer;
  border: 0;
  background: transparent;
}

.field-remove:hover {
  color: #e88a8a;
}

.row-remove {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  font-size: 11px;
  color: var(--wf-text-4);
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: 4px;
  background: transparent;
}

.row-remove:hover {
  color: #e88a8a;
  background: rgba(232, 138, 138, 0.1);
}

.empty-tip {
  padding: 12px;
  font-size: 10.5px;
  line-height: 1.7;
  color: var(--wf-text-4);
  border: 1px dashed var(--wf-border-strong);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.015);
}

.vector-table__note {
  margin-top: 8px;
  font-size: 10px;
  line-height: 1.6;
  color: var(--wf-text-4);
}
</style>
