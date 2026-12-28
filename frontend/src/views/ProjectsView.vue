<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import AppBrand from '@/components/common/AppBrand.vue'
import ProjectCard from '@/components/projects/ProjectCard.vue'
import ProjectFormDialog from '@/components/projects/ProjectFormDialog.vue'
import TiandituImportDialog from '@/components/projects/TiandituImportDialog.vue'
import { projectStore } from '@/stores/projectStore'
import { formatNumber } from '@/utils/format'

const router = useRouter()
const route = useRoute()

const keyword = ref('')
const sortBy = ref('updated')
const dialogVisible = ref(false)
const dialogMode = ref('create')
const editingProject = ref(null)
const submitting = ref(false)
const importInput = ref(null)
const importing = ref(false)
const tiandituVisible = ref(false)

const stats = computed(() => {
  const projects = projectStore.state.projects
  const cells = projects.reduce((sum, project) => sum + project.width * project.height, 0)
  return {
    total: projects.length,
    cells,
    averageSize: projects.length ? Math.round(Math.sqrt(cells / projects.length)) : 0,
  }
})

const visibleProjects = computed(() => {
  const key = keyword.value.trim().toLowerCase()
  let list = projectStore.projects.value

  if (key) {
    list = list.filter(
      (project) =>
        project.name.toLowerCase().includes(key) ||
        (project.description || '').toLowerCase().includes(key),
    )
  }

  const sorted = [...list]
  if (sortBy.value === 'created') {
    sorted.sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
  } else if (sortBy.value === 'name') {
    sorted.sort((a, b) => a.name.localeCompare(b.name, 'zh-Hans-CN'))
  }

  return sorted
})

const hasProjects = computed(() => projectStore.state.projects.length > 0)

function openCreateDialog() {
  editingProject.value = null
  dialogMode.value = 'create'
  dialogVisible.value = true
}

function openEditDialog(project) {
  editingProject.value = project
  dialogMode.value = 'edit'
  dialogVisible.value = true
}

function openEditor(project) {
  router.push(`/editor/${project.id}`)
}

function openGeneration(project) {
  router.push({ path: '/create', query: { projectId: project.id } })
}

async function handleSubmit(payload) {
  submitting.value = true

  try {
    if (dialogMode.value === 'edit' && editingProject.value) {
      await projectStore.updateProject(editingProject.value.id, {
        name: payload.name,
        description: payload.description,
      })
      ElMessage.success('项目信息已更新')
      dialogVisible.value = false
      return
    }

    const project = await projectStore.createProject({
      name: payload.name,
      description: payload.description,
      width: payload.width,
      height: payload.height,
    })
    dialogVisible.value = false
    ElMessage.success(`项目「${project.name}」已创建，请配置地图生成参数`)
    router.push({ path: '/create', query: { projectId: project.id } })
  } catch (error) {
    ElMessage.error(`操作失败：${error?.message || '请稍后重试'}`)
  } finally {
    submitting.value = false
  }
}

async function handleRemove(project) {
  try {
    await ElMessageBox.confirm(
      `删除后「${project.name}」的地图数据将无法恢复，确定继续吗？`,
      '删除项目',
      {
        confirmButtonText: '删除项目',
        cancelButtonText: '取消',
        type: 'warning',
        confirmButtonClass: 'el-button--danger',
      },
    )
  } catch {
    return
  }

  try {
    await projectStore.deleteProject(project.id)
    ElMessage.success('项目已删除')
  } catch (error) {
    ElMessage.error(`删除失败：${error?.message || '请稍后重试'}`)
  }
}

async function handleCopy(project) {
  try {
    const copy = await projectStore.copyProject(project.id)
    ElMessage.success(`已复制为「${copy.name}」`)
  } catch (error) {
    ElMessage.error(`复制失败：${error?.message || '请稍后重试'}`)
  }
}

function triggerImport() {
  if (!importing.value) {
    importInput.value?.click()
  }
}

function handleTiandituImported(project) {
  router.push(`/editor/${project.id}`)
}

async function handleImportFile(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return

  if (file.size > 64 * 1024 * 1024) {
    ElMessage.error('导入失败：JSON 文件不能超过 64 MB')
    return
  }

  importing.value = true
  try {
    let document
    try {
      document = JSON.parse((await file.text()).replace(/^\uFEFF/, ''))
    } catch {
      throw new Error('文件不是有效的 JSON')
    }

    if (
      !document ||
      document.schema_version !== '1.0' ||
      !Number.isInteger(document.width) ||
      !Number.isInteger(document.height) ||
      (!Array.isArray(document.cells) && !document.raster)
    ) {
      throw new Error('不是 WorldForge 导出的地图 JSON')
    }

    await ElMessageBox.confirm(
      `将导入「${document.name || file.name}」，尺寸 ${document.width} × ${document.height}，` +
        `包含 ${document.layers?.length || 0} 个图层和 ${document.features?.length || 0} 个要素。` +
        '导入后会创建一个新项目，不会覆盖现有项目。',
      '导入地图项目',
      {
        confirmButtonText: '开始导入',
        cancelButtonText: '取消',
        type: 'info',
      },
    )

    const project = await projectStore.importProject(document, {
      name: document.name,
      description: '从 JSON 备份导入',
    })
    ElMessage.success(`项目「${project.name}」导入成功`)
    router.push(`/editor/${project.id}`)
  } catch (error) {
    if (error === 'cancel' || error === 'close') return
    ElMessage.error(`导入失败：${error?.message || '请检查 JSON 文件'}`)
  } finally {
    importing.value = false
  }
}

function handleCreateFromQuery() {
  if (route.query.create === '1') {
    openCreateDialog()
    router.replace({ path: '/projects' })
  }
}

watch(() => route.query.create, handleCreateFromQuery)
onMounted(async () => {
  await projectStore.fetchProjects()
  handleCreateFromQuery()
})
</script>

<template>
  <div class="projects-page">
    <div class="wf-ambient" />

    <header class="page-nav">
      <div class="page-nav__inner">
        <div class="page-nav__left">
          <AppBrand />
          <span class="page-nav__divider" />
          <nav class="page-nav__links">
            <router-link to="/">首页</router-link>
            <router-link to="/projects" class="is-active">项目管理</router-link>
          </nav>
        </div>
        <div class="page-nav__actions">
          <el-button @click="router.push('/')">返回首页</el-button>
          <el-button @click="tiandituVisible = true">
            <el-icon class="btn-icon"><MapLocation /></el-icon>
            天地图导入
          </el-button>
          <el-button :loading="importing" @click="triggerImport">
            <el-icon class="btn-icon"><Upload /></el-icon>
            导入 JSON
          </el-button>
          <el-button type="primary" @click="openCreateDialog">
            <el-icon class="btn-icon"><Plus /></el-icon>
            新建项目
          </el-button>
        </div>
      </div>
    </header>

    <main class="projects-main">
      <section class="page-head">
        <div>
          <span class="wf-kicker">工作台</span>
          <h1>我的地图项目</h1>
          <p>每个项目包含一张主地图。打开项目继续编辑，或从生成参数开始一个新世界。</p>
        </div>
        <div class="page-head__stats">
          <div class="stat">
            <span>项目总数</span>
            <strong class="wf-mono">{{ stats.total }}</strong>
          </div>
          <div class="stat">
            <span>累计格数</span>
            <strong class="wf-mono">{{ formatNumber(stats.cells) }}</strong>
          </div>
          <div class="stat">
            <span>平均边长</span>
            <strong class="wf-mono">{{ stats.averageSize || '—' }}</strong>
          </div>
        </div>
      </section>

      <el-alert
        v-if="projectStore.state.error"
        class="load-error"
        type="error"
        :closable="false"
        show-icon
        :title="projectStore.state.error"
      >
        <el-button size="small" @click="projectStore.fetchProjects()">重新加载</el-button>
      </el-alert>

      <section class="toolbar">
        <el-input
          v-model="keyword"
          class="toolbar__search"
          placeholder="搜索项目名称或简介"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-select v-model="sortBy" class="toolbar__sort" placeholder="排序">
          <el-option label="按最近更新" value="updated" />
          <el-option label="按创建时间" value="created" />
          <el-option label="按名称" value="name" />
        </el-select>
        <span class="toolbar__count">共 {{ visibleProjects.length }} 个项目</span>
      </section>

      <section v-if="visibleProjects.length" v-loading="projectStore.state.loading" class="project-grid">
        <ProjectCard
          v-for="project in visibleProjects"
          :key="project.id"
          :project="project"
          @open="openEditor(project)"
          @generate="openGeneration(project)"
          @edit="openEditDialog(project)"
          @copy="handleCopy(project)"
          @remove="handleRemove(project)"
        />
      </section>

      <section v-else-if="!projectStore.state.loading && !projectStore.state.error" class="empty">
        <div class="empty__art">
          <svg width="58" height="58" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.2">
            <path d="M3 6.5 9 4l6 2.5L21 4v13.5L15 20l-6-2.5L3 20z" />
            <path d="M9 4v13.5M15 6.5V20" opacity=".6" />
          </svg>
        </div>
        <h2>{{ hasProjects ? '没有匹配的项目' : '还没有地图项目' }}</h2>
        <p>
          {{
            hasProjects
              ? '换一个关键词试试，或清空搜索条件。'
              : '创建第一个项目，设定地图尺寸与地形参数，开始锻造你的世界。'
          }}
        </p>
        <el-button v-if="hasProjects" @click="keyword = ''">清空搜索</el-button>
        <el-button v-else type="primary" @click="openCreateDialog">新建第一个项目</el-button>
      </section>
    </main>

    <input
      ref="importInput"
      class="import-input"
      type="file"
      accept=".json,application/json"
      @change="handleImportFile"
    />

    <TiandituImportDialog v-model="tiandituVisible" @imported="handleTiandituImported" />

    <ProjectFormDialog
      v-model="dialogVisible"
      :mode="dialogMode"
      :project="editingProject"
      :loading="submitting"
      @submit="handleSubmit"
    />
  </div>
</template>

<style scoped>
.projects-page {
  position: relative;
  min-height: 100%;
}

.import-input {
  display: none;
}

.page-nav {
  position: sticky;
  top: 0;
  z-index: 20;
  border-bottom: 1px solid rgba(37, 45, 58, 0.75);
  background: rgba(10, 12, 16, 0.82);
  backdrop-filter: blur(14px);
}

.page-nav__inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  max-width: 1200px;
  height: 64px;
  padding: 0 32px;
  margin: 0 auto;
}

.page-nav__left {
  display: flex;
  gap: 16px;
  align-items: center;
}

.page-nav__divider {
  width: 1px;
  height: 18px;
  background: var(--wf-border);
}

.page-nav__links {
  display: flex;
  gap: 18px;
  font-size: 13px;
  color: var(--wf-text-3);
}

.page-nav__links a:hover {
  color: var(--wf-text);
}

.page-nav__links .is-active {
  color: var(--wf-text);
}

.page-nav__actions {
  display: flex;
  align-items: center;
}

.btn-icon {
  margin-right: 4px;
}

.projects-main {
  position: relative;
  z-index: 1;
  max-width: 1200px;
  padding: 40px 32px 72px;
  margin: 0 auto;
}

.page-head {
  display: flex;
  gap: 32px;
  align-items: flex-end;
  justify-content: space-between;
  padding-bottom: 26px;
}

.page-head h1 {
  margin: 12px 0 8px;
  font-size: 30px;
  font-weight: 700;
  letter-spacing: -0.01em;
}

.page-head p {
  max-width: 520px;
  font-size: 13px;
  color: var(--wf-text-3);
}

.page-head__stats {
  display: flex;
  flex: none;
  gap: 26px;
  padding: 12px 20px;
  border: 1px solid var(--wf-border);
  border-radius: var(--wf-radius);
  background: rgba(22, 27, 35, 0.72);
}

.stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.stat span {
  font-size: 11px;
  color: var(--wf-text-3);
}

.stat strong {
  font-size: 18px;
  font-weight: 600;
}

.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
  padding-bottom: 20px;
  margin-bottom: 20px;
  border-bottom: 1px solid var(--wf-border-soft);
}

.toolbar__search {
  max-width: 280px;
}

.toolbar__sort {
  width: 148px;
}

.toolbar__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--wf-text-4);
}

.project-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  min-height: 160px;
}

.load-error {
  margin-bottom: 16px;
}

.empty {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: center;
  justify-content: center;
  padding: 76px 24px;
  text-align: center;
  border: 1px dashed var(--wf-border-strong);
  border-radius: var(--wf-radius-lg);
  background: rgba(18, 22, 29, 0.55);
}

.empty__art {
  display: grid;
  place-items: center;
  width: 84px;
  height: 84px;
  margin-bottom: 4px;
  color: #8a7cff;
  border: 1px solid var(--wf-border);
  border-radius: 20px;
  background: radial-gradient(circle at 50% 30%, rgba(109, 92, 255, 0.2), transparent 65%);
}

.empty h2 {
  font-size: 18px;
  font-weight: 600;
}

.empty p {
  max-width: 420px;
  font-size: 13px;
  color: var(--wf-text-3);
}

.empty .el-button {
  margin-top: 8px;
}

@media (max-width: 1120px) {
  .project-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .page-head {
    flex-direction: column;
    align-items: flex-start;
  }
}

@media (max-width: 760px) {
  .project-grid {
    grid-template-columns: 1fr;
  }

  .page-nav__links {
    display: none;
  }
}
</style>
