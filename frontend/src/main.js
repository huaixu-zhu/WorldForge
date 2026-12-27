import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import * as ElementPlusIcons from '@element-plus/icons-vue'

import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import '@/styles/tokens.css'
import '@/styles/base.css'

import App from './App.vue'
import router from './router'

const app = createApp(App)

Object.entries(ElementPlusIcons).forEach(([name, icon]) => {
  app.component(name, icon)
})

app.use(ElementPlus)
app.use(router)
app.mount('#app')
