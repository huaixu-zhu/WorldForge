<script setup>
import { useRouter } from 'vue-router'
import AppBrand from '@/components/common/AppBrand.vue'
import MapPreview from '@/components/common/MapPreview.vue'

const router = useRouter()

const features = [
  {
    icon: 'MagicStick',
    title: '参数化地形生成',
    desc: '大陆数量、海洋比例、山脉与森林密度、河流湖泊数量与随机种子，全部可配置。',
  },
  {
    icon: 'DataLine',
    title: '结构化地图文档',
    desc: '地图不是一张截图。每格的高度、湿度与地形都会被记录，随时导出为结构化 JSON。',
  },
  {
    icon: 'Brush',
    title: '逐格地形编辑',
    desc: '地形画笔、橡皮擦，以及水域、森林、山脉快捷工具，配合笔刷大小精细控制。',
  },
  {
    icon: 'Grid',
    title: '图层与地图要素',
    desc: '地形、水文、生态、标注四类图层可独立显隐；河流与城市标记作为独立要素管理。',
  },
  {
    icon: 'Refresh',
    title: '可复现的随机种子',
    desc: '相同参数与种子始终生成同一张地图，便于分享设定、复刻世界与继续迭代。',
  },
  {
    icon: 'Download',
    title: 'PNG 与 JSON 导出',
    desc: '导出干净的地图图片，或包含完整栅格与要素数据的地图文档，不夹带编辑器界面。',
  },
]

const workflow = [
  { step: '01', title: '创建项目', desc: '填写项目名称、简介与地图尺寸（64–1024 格），建立一张主地图。' },
  { step: '02', title: '配置生成', desc: '选择随机生成或空白底图，调整参数并生成第一版地形。' },
  { step: '03', title: '精细编辑', desc: '用左侧工具栏与右侧图层面板逐格打磨大陆、山脉与水系。' },
  { step: '04', title: '保存与导出', desc: '保存项目后继续编辑，或导出 PNG 图片与 JSON 数据。' },
]

function goProjects() {
  router.push('/projects')
}

function createProject() {
  router.push({ path: '/projects', query: { create: '1' } })
}
</script>

<template>
  <div class="home">
    <div class="wf-ambient" />

    <header class="home-nav">
      <div class="home-nav__inner">
        <AppBrand />
        <nav class="home-nav__links">
          <a href="#features">产品能力</a>
          <a href="#workflow">工作流程</a>
          <a href="#scope">版本边界</a>
        </nav>
        <div class="home-nav__actions">
          <el-button text @click="goProjects">进入工作台</el-button>
          <el-button type="primary" @click="createProject">创建地图</el-button>
        </div>
      </div>
    </header>

    <main class="home-main">
      <section class="hero">
        <div class="hero__copy">
          <div class="wf-kicker">
            <span class="wf-dot" />
            面向创作者的地图工作台 · V1.0
          </div>
          <h1 class="hero__title">
            把脑海里的世界<br />
            <span class="wf-gradient-text">锻造成一张可编辑的地图</span>
          </h1>
          <p class="hero__desc">
            WorldForge 专注于虚拟世界的地理内容：生成大陆轮廓、地形与水域，
            再用专业的地图编辑器逐格打磨，最后以图片或结构化数据交付。
          </p>
          <div class="hero__actions">
            <el-button type="primary" size="large" @click="goProjects">
              进入工作台
              <el-icon class="hero__arrow"><ArrowRight /></el-icon>
            </el-button>
            <el-button size="large" @click="createProject">从空白项目开始</el-button>
          </div>
          <ul class="hero__stats">
            <li>
              <strong class="wf-mono">262,144</strong>
              <span>单图最大格数</span>
            </li>
            <li>
              <strong class="wf-mono">11</strong>
              <span>地形类型</span>
            </li>
            <li>
              <strong>PNG / JSON</strong>
              <span>导出格式</span>
            </li>
          </ul>
        </div>

        <div class="hero__visual">
          <div class="hero__glow" />
          <div class="hero-card">
            <div class="hero-card__bar">
              <span class="hero-card__dot" />
              <span class="hero-card__dot" />
              <span class="hero-card__dot" />
              <em class="wf-mono">northfall.wfmap</em>
              <span class="hero-card__scale wf-mono">150%</span>
            </div>
            <div class="hero-card__stage">
              <MapPreview :width="512" :height="512" :hue="252" class="hero-card__map" />
              <div class="hero-chip hero-chip--tool">
                <span class="hero-chip__swatch" />
                地形画笔 · 森林
              </div>
              <div class="hero-chip hero-chip--layer">图层 4 / 4 可见</div>
            </div>
            <div class="hero-card__panel">
              <div>
                <span>地图尺寸</span>
                <b class="wf-mono">512 × 512</b>
              </div>
              <div>
                <span>随机种子</span>
                <b class="wf-mono">202601</b>
              </div>
              <div>
                <span>地形图层</span>
                <b>地形 / 水文 / 生态 / 标注</b>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="features" class="section">
        <div class="section__head">
          <span class="wf-kicker">产品能力</span>
          <h2>为地图创作准备的一整套工具</h2>
          <p>所有编辑都写入同一份地图文档，所见即所存。</p>
        </div>
        <div class="feature-grid">
          <article v-for="item in features" :key="item.title" class="feature-card">
            <span class="feature-card__icon">
              <el-icon :size="18"><component :is="item.icon" /></el-icon>
            </span>
            <h3>{{ item.title }}</h3>
            <p>{{ item.desc }}</p>
          </article>
        </div>
      </section>

      <section id="workflow" class="section">
        <div class="section__head">
          <span class="wf-kicker">工作流程</span>
          <h2>从空白到成图，只要四步</h2>
        </div>
        <ol class="workflow">
          <li v-for="item in workflow" :key="item.step" class="workflow__item">
            <span class="workflow__step wf-mono">{{ item.step }}</span>
            <h3>{{ item.title }}</h3>
            <p>{{ item.desc }}</p>
          </li>
        </ol>
      </section>

      <section id="scope" class="scope">
        <div class="scope__copy">
          <span class="wf-kicker">版本边界</span>
          <h2>V1.0 专注地图本身</h2>
          <p>
            不包含角色、剧情与文明模拟，也不依赖任何 AI 服务。
            AI 助手与自然语言修改规划于 V2.0，当前界面中的入口仅作能力占位。
          </p>
        </div>
        <ul class="scope__list">
          <li><el-icon><CircleCheck /></el-icon> 项目管理与地图持久化</li>
          <li><el-icon><CircleCheck /></el-icon> 随机种子复现的地形生成</li>
          <li><el-icon><CircleCheck /></el-icon> 缩放、平移与格坐标换算</li>
          <li><el-icon><CircleCheck /></el-icon> PNG 与 JSON 导出</li>
        </ul>
      </section>

      <section class="cta">
        <div>
          <h2>准备好锻造你的第一个世界了吗？</h2>
          <p>创建项目，设定尺寸与地形参数，进入专业地图编辑器。</p>
        </div>
        <div class="cta__actions">
          <el-button type="primary" size="large" @click="createProject">创建地图项目</el-button>
          <el-button size="large" text @click="goProjects">查看已有项目</el-button>
        </div>
      </section>
    </main>

    <footer class="home-footer">
      <AppBrand to="/" badge="V1.0" />
      <p>本地优先 · 单用户 · 地图数据始终由你掌控</p>
    </footer>
  </div>
</template>

<style scoped>
.home {
  position: relative;
  min-height: 100%;
  overflow-x: hidden;
}

/* 顶部导航 */
.home-nav {
  position: sticky;
  top: 0;
  z-index: 20;
  border-bottom: 1px solid rgba(37, 45, 58, 0.7);
  background: rgba(10, 12, 16, 0.78);
  backdrop-filter: blur(14px);
}

.home-nav__inner {
  display: flex;
  align-items: center;
  gap: 40px;
  max-width: 1200px;
  height: 64px;
  padding: 0 32px;
  margin: 0 auto;
}

.home-nav__links {
  display: flex;
  gap: 28px;
  margin-right: auto;
  font-size: 13px;
  color: var(--wf-text-2);
}

.home-nav__links a {
  transition: color 0.15s ease;
}

.home-nav__links a:hover {
  color: var(--wf-text);
}

.home-nav__actions {
  display: flex;
  align-items: center;
}

.home-main {
  position: relative;
  z-index: 1;
  max-width: 1200px;
  padding: 0 32px 96px;
  margin: 0 auto;
}

/* Hero */
.hero {
  display: grid;
  grid-template-columns: minmax(0, 1.04fr) minmax(0, 0.96fr);
  gap: 64px;
  align-items: center;
  padding: 88px 0 72px;
}

.hero__title {
  margin: 22px 0 20px;
  font-size: 46px;
  font-weight: 700;
  line-height: 1.22;
  letter-spacing: -0.02em;
}

.hero__desc {
  max-width: 520px;
  font-size: 15px;
  line-height: 1.85;
  color: var(--wf-text-2);
}

.hero__actions {
  display: flex;
  gap: 12px;
  margin-top: 32px;
}

.hero__arrow {
  margin-left: 4px;
}

.hero__stats {
  display: flex;
  gap: 44px;
  padding: 26px 0 0;
  margin: 36px 0 0;
  list-style: none;
  border-top: 1px solid var(--wf-border-soft);
}

.hero__stats li {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.hero__stats strong {
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.01em;
  color: var(--wf-text);
}

.hero__stats span {
  font-size: 12px;
  color: var(--wf-text-3);
}

/* Hero 视觉：地图编辑器窗口 */
.hero__visual {
  position: relative;
  padding: 18px 0 18px 10px;
}

.hero__glow {
  position: absolute;
  inset: -12% -18%;
  border-radius: 50%;
  background: radial-gradient(closest-side, rgba(109, 92, 255, 0.26), transparent 72%);
  filter: blur(30px);
  pointer-events: none;
}

.hero-card {
  position: relative;
  overflow: hidden;
  border: 1px solid rgba(52, 64, 82, 0.9);
  border-radius: 14px;
  background: var(--wf-panel);
  box-shadow: var(--wf-shadow-lg);
}

.hero-card__bar {
  display: flex;
  align-items: center;
  gap: 7px;
  height: 38px;
  padding: 0 14px;
  border-bottom: 1px solid var(--wf-border-soft);
  background: #131820;
}

.hero-card__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #2f3948;
}

.hero-card__bar em {
  margin-left: 8px;
  font-size: 11px;
  font-style: normal;
  color: var(--wf-text-3);
}

.hero-card__scale {
  padding: 1px 8px;
  margin-left: auto;
  font-size: 11px;
  color: var(--wf-text-2);
  border: 1px solid var(--wf-border);
  border-radius: 999px;
}

.hero-card__stage {
  position: relative;
  padding: 16px 16px 0;
}

.hero-card__map {
  border-radius: 8px;
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45);
}

.hero-chip {
  position: absolute;
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 11px;
  font-size: 11px;
  color: var(--wf-text-2);
  border: 1px solid var(--wf-border-strong);
  border-radius: 8px;
  background: rgba(16, 20, 27, 0.86);
  backdrop-filter: blur(8px);
  box-shadow: var(--wf-shadow-sm);
}

.hero-chip--tool {
  top: 26px;
  left: 26px;
}

.hero-chip--layer {
  right: 26px;
  bottom: 16px;
}

.hero-chip__swatch {
  width: 9px;
  height: 9px;
  border-radius: 2px;
  background: #3f7d58;
  box-shadow: 0 0 0 2px rgba(63, 125, 88, 0.24);
}

.hero-card__panel {
  display: grid;
  gap: 8px;
  padding: 16px 18px 18px;
}

.hero-card__panel div {
  display: flex;
  gap: 12px;
  font-size: 11px;
  color: var(--wf-text-3);
}

.hero-card__panel b {
  font-weight: 500;
  color: var(--wf-text-2);
}

/* 通用分区 */
.section {
  padding: 64px 0 8px;
}

.section__head {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 34px;
}

.section__head h2 {
  font-size: 27px;
  font-weight: 650;
  letter-spacing: -0.01em;
}

.section__head p {
  font-size: 13px;
  color: var(--wf-text-3);
}

.feature-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.feature-card {
  padding: 22px 22px 24px;
  border: 1px solid var(--wf-border);
  border-radius: var(--wf-radius);
  background: linear-gradient(180deg, rgba(28, 34, 44, 0.9), rgba(20, 25, 32, 0.9));
  transition: border-color 0.18s ease, transform 0.18s ease;
}

.feature-card:hover {
  border-color: var(--wf-accent-line);
  transform: translateY(-2px);
}

.feature-card__icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  margin-bottom: 16px;
  color: #b0a4ff;
  border: 1px solid rgba(109, 92, 255, 0.32);
  border-radius: 9px;
  background: var(--wf-accent-soft);
}

.feature-card h3 {
  margin-bottom: 8px;
  font-size: 14px;
  font-weight: 600;
}

.feature-card p {
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--wf-text-3);
}

/* 工作流程 */
.workflow {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0;
  padding: 0;
  margin: 0;
  list-style: none;
  border-top: 1px solid var(--wf-border-soft);
}

.workflow__item {
  position: relative;
  padding: 22px 24px 0 0;
}

.workflow__item::before {
  position: absolute;
  top: -4px;
  left: 0;
  width: 7px;
  height: 7px;
  content: '';
  border-radius: 50%;
  background: var(--wf-accent);
  box-shadow: 0 0 0 4px rgba(109, 92, 255, 0.14);
}

.workflow__step {
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--wf-accent-strong);
}

.workflow__item h3 {
  margin: 6px 0 8px;
  font-size: 15px;
  font-weight: 600;
}

.workflow__item p {
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--wf-text-3);
}

/* 版本边界 */
.scope {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.8fr);
  gap: 48px;
  padding: 32px;
  margin-top: 72px;
  border: 1px solid var(--wf-border);
  border-radius: var(--wf-radius-lg);
  background:
    radial-gradient(600px 220px at 0% 0%, rgba(109, 92, 255, 0.12), transparent 60%),
    var(--wf-surface);
}

.scope__copy h2 {
  margin: 12px 0 10px;
  font-size: 20px;
  font-weight: 650;
}

.scope__copy p {
  max-width: 560px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--wf-text-3);
}

.scope__list {
  display: grid;
  gap: 12px;
  align-content: center;
  padding: 0;
  margin: 0;
  list-style: none;
  font-size: 13px;
  color: var(--wf-text-2);
}

.scope__list li {
  display: flex;
  align-items: center;
  gap: 10px;
}

.scope__list .el-icon {
  color: var(--wf-success);
}

/* CTA */
.cta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 32px;
  padding: 40px 44px;
  margin-top: 24px;
  border: 1px solid var(--wf-accent-line);
  border-radius: var(--wf-radius-lg);
  background:
    radial-gradient(520px 220px at 12% 0%, rgba(109, 92, 255, 0.2), transparent 62%),
    linear-gradient(120deg, #171b26 0%, #131722 100%);
}

.cta h2 {
  font-size: 22px;
  font-weight: 650;
}

.cta p {
  margin-top: 8px;
  font-size: 13px;
  color: var(--wf-text-3);
}

.cta__actions {
  display: flex;
  gap: 8px;
  flex: none;
}

.home-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  max-width: 1200px;
  padding: 28px 32px 40px;
  margin: 0 auto;
  border-top: 1px solid var(--wf-border-soft);
}

.home-footer p {
  font-size: 12px;
  color: var(--wf-text-4);
}

@media (max-width: 1080px) {
  .hero {
    grid-template-columns: 1fr;
    gap: 40px;
    padding-top: 56px;
  }

  .hero__title {
    font-size: 38px;
  }

  .feature-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .workflow {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 28px 0;
  }

  .scope {
    grid-template-columns: 1fr;
    gap: 24px;
  }

  .home-nav__links {
    display: none;
  }
}
</style>
