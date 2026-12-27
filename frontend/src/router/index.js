import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: 'WorldForge · 虚拟世界地图工作台' },
  },
  {
    path: '/projects',
    name: 'projects',
    component: () => import('@/views/ProjectsView.vue'),
    meta: { title: '项目管理 · WorldForge' },
  },
  {
    path: '/create',
    name: 'map-create',
    component: () => import('@/views/MapCreateView.vue'),
    meta: { title: '创建地图 · WorldForge' },
  },
  {
    path: '/editor/:projectId',
    name: 'editor',
    component: () => import('@/views/EditorView.vue'),
    meta: { title: '地图编辑器 · WorldForge' },
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/',
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.afterEach((to) => {
  document.title = to.meta.title || 'WorldForge'
})

export default router
