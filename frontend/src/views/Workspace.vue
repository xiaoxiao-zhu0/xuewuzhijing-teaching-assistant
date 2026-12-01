<template>
  <div class="workspace-page dashboard-page">
    <header class="page-intro">
      <div><h1>从一个教学想法开始</h1><p>准备课程、整理资料，再到课堂中演练。</p></div>
      <el-button @click="router.push('/ai-dialogue')"><el-icon><ChatLineRound /></el-icon>开始对话</el-button>
    </header>
    <nav class="workflow-links" aria-label="备课快捷入口">
      <button v-for="item in shortcuts" :key="item.path" type="button" @click="router.push(item.path)">
        <el-icon class="shortcut-icon"><component :is="item.icon" /></el-icon>
        <div><strong>{{ item.title }}</strong><span>{{ item.description }}</span></div>
        <el-icon class="shortcut-arrow"><ArrowRight /></el-icon>
      </button>
    </nav>
    <PreparationProjects />
    <div class="workspace-bottom">
      <section class="recent-section">
        <div class="section-head"><h2>最近参与的实验</h2><el-button text @click="router.push('/virtual-lab')">查看全部<el-icon><ArrowRight /></el-icon></el-button></div>
        <div v-if="!recentExperiments.length" class="recent-empty"><el-icon><Cpu /></el-icon><div><h3>从一次实验开始探索</h3><p>完成实验后，可以在这里回顾最近的活动。</p></div></div>
        <button v-for="item in recentExperiments" :key="item.name + item.time" type="button" class="recent-row" @click="openExperiment(item)"><el-icon><Cpu /></el-icon><span>{{ item.name }}</span><time>{{ formatTime(item.time) }}</time><el-icon><ArrowRight /></el-icon></button>
      </section>
      <section class="workflow-guide">
        <div class="section-head"><h2>一次备课的三个步骤</h2></div>
        <ol><li><span>01</span><div><strong>说明教学目标</strong><p>新建备课，记录主题、对象和时长。</p></div></li><li><span>02</span><div><strong>加入你的资料</strong><p>引用讲义或教材，生成课件草稿。</p></div></li><li><span>03</span><div><strong>核对与课堂演练</strong><p>编辑课件内容，在模拟课堂中试讲。</p></div></li></ol>
      </section>
    </div>
  </div>
</template>
<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ChatLineRound, ArrowRight, Cpu, Monitor } from '@element-plus/icons-vue'
import PreparationProjects from '../components/PreparationProjects.vue'
const router = useRouter()
const recentExperiments = ref([])
const shortcuts = [
  { path: '/ai-dialogue', icon: ChatLineRound, title: '对话备课', description: '梳理目标，生成课件与教案' },
  { path: '/simulate-class', icon: Monitor, title: '课堂演练', description: '模拟提问，调整教学节奏' },
  { path: '/virtual-lab', icon: Cpu, title: '互动实验', description: '探索算法与计算机基础' }
]
const experimentNames = { '排序算法可视化': 'sorting', '网络拓扑仿真': 'network', '数据结构可视化': 'datastructure', '进程调度模拟': 'process', '内存管理模拟': 'memory', '图算法可视化': 'graph', '缓存替换模拟': 'cache', '进制转换练习': 'binary' }
const openExperiment = item => {
  const id = Object.values(experimentNames).includes(item.id) ? item.id : experimentNames[item.name]
  router.push(id ? { path: '/virtual-lab', query: { experiment: id } } : '/virtual-lab')
}
const formatTime = value => {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}
onMounted(() => {
  try {
    const user = JSON.parse(sessionStorage.getItem('userInfo') || '{}').username || 'guest'
    const owner = ['游客', 'guest'].includes(user) ? localStorage.getItem('guestId') : user
    const saved = JSON.parse(localStorage.getItem('experimentHistory:' + owner) || '[]')
    recentExperiments.value = Array.isArray(saved) ? saved.filter(item => item && typeof item.name === 'string').slice(0, 4) : []
  } catch { recentExperiments.value = [] }
})
</script>
<style scoped>
.workflow-links { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 14px; margin-bottom: 36px; }
.workflow-links button { display: flex; align-items: center; gap: 13px; padding: 20px 18px; border: 1px solid var(--ui-line); border-radius: 10px; background: #fff; cursor: pointer; text-align: left; color: var(--ui-secondary); transition: background .15s; }
.workflow-links button:hover { background: var(--ui-surface); }
.shortcut-icon { font-size: 21px; }
.workflow-links strong { display: block; font-size: 14px; font-weight: 500; color: var(--ui-text); }
.workflow-links span { display: block; margin-top: 5px; font-size: 12px; line-height: 1.7; color: var(--ui-muted); }
.shortcut-arrow { margin-left: auto; font-size: 12px; color: var(--ui-muted); }
.workspace-bottom { display: grid; grid-template-columns: 1.15fr 1fr; gap: 44px; margin-top: 36px; padding-top: 26px; border-top: 1px solid var(--ui-line); }
.recent-row { display: flex; align-items: center; gap: 12px; width: 100%; padding: 16px 0; border: 0; border-bottom: 1px solid var(--ui-line); background: #fff; text-align: left; color: var(--ui-secondary); cursor: pointer; font-size: 13px; }
.recent-row:hover { color: var(--ui-text); }
.recent-row time { margin-left: auto; color: var(--ui-muted); font-size: 12px; }
.recent-empty { display: flex; gap: 14px; align-items: center; padding: 28px 0; color: #a1a198; }
.recent-empty > .el-icon { font-size: 28px; }
.recent-empty h3 { margin: 0; color: var(--ui-secondary); font-size: 13px; font-weight: 400; }
.recent-empty p { margin: 7px 0 0; color: var(--ui-muted); font-size: 12px; line-height: 1.8; }
.workflow-guide ol { margin: 0; padding: 0; list-style: none; }
.workflow-guide li { display: flex; gap: 14px; padding: 10px 0; }
.workflow-guide li > span { color: #b5b5ac; font-size: 12px; padding-top: 2px; font-variant-numeric: tabular-nums; }
.workflow-guide strong { font-size: 13px; font-weight: 400; }
.workflow-guide p { margin: 5px 0 0; color: var(--ui-muted); font-size: 12px; line-height: 1.7; }
@media (max-width: 1100px) { .workflow-links { gap: 10px; } .workflow-links button { flex-wrap: wrap; gap: 9px; padding: 16px 12px; } .shortcut-arrow { display: none; } .workspace-bottom { gap: 24px; } }
</style>
