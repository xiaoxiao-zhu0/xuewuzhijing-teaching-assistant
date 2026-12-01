<template>
  <div class="dashboard-page">
    <PreparationProjects />
    <section class="hero-card">
      <div class="hero-copy">
        <span class="hero-badge">AI通识与计算机基础教学平台 · 演示版</span>
        <h1>AI赋能自主学习，让知识获取更高效、更个性化</h1>
        <p>
          面向AI通识教育与计算机基础课程，集AI智能学习、虚拟仿真实验、教学资源管理于一体。
          教师可快速制作课件、管理教学资源；学生可通过AI对话自主学习、参与虚拟实验、获得个性化辅导。
          支持教学课件、虚拟仿真实验、教学案例等多样化教学资源。趋势、能力与用户分布图为示例数据。
        </p>
        <div class="hero-actions">
          <el-button type="primary" round @click="goTo('/virtual-lab')">虚拟仿真实验</el-button>
          <el-button round @click="goTo('/ai-dialogue')">AI智能学习</el-button>
        </div>
      </div>
      <div class="hero-stats">
        <article v-for="item in summaryCards" :key="item.label" class="metric-card" :class="item.tone">
          <div class="metric-top">
            <span class="metric-label">{{ item.label }}</span>
            <span class="metric-chip">{{ item.tag }}</span>
          </div>
          <div class="metric-value">{{ item.value }}</div>
          <div class="metric-meta">{{ item.meta }}</div>
        </article>
      </div>
    </section>

    <section class="content-grid">
      <!-- 左侧：近7日使用趋势 + 下方两个图表 -->
      <div class="left-column">
        <article class="panel panel-trend">
          <div class="panel-head">
            <div>
              <h3>近 7 日教学使用趋势</h3>
            </div>
          </div>
          <div ref="trendRef" class="chart trend-chart"></div>
        </article>

        <!-- 下方两个图表 1:1 排列 -->
        <div class="bottom-charts">
          <article class="panel panel-radar">
            <div class="panel-head">
              <div>
                <h3>教学体验维度</h3>
              </div>
            </div>
            <div ref="radarRef" class="chart radar-chart"></div>
          </article>

          <article class="panel panel-donut">
            <div class="panel-head">
              <div>
                <h3>用户分布统计</h3>
              </div>
            </div>
            <div ref="donutRef" class="chart donut-chart"></div>
            <div class="region-list">
              <div v-for="item in donutData" :key="item.name" class="region-item">
                <span class="region-name">{{ item.name }}</span>
                <span class="region-bar">
                  <i :style="{ width: `${Math.max(12, (item.value / topRegionValue) * 100)}%` }"></i>
                </span>
                <strong class="region-value">{{ item.value }}</strong>
              </div>
            </div>
          </article>
        </div>
      </div>

      <!-- 右侧：最近实验 + 活跃日历 -->
      <div class="right-column">
        <article class="panel panel-experiments">
          <div class="panel-head">
            <div>
              <h3>最近参与实验</h3>
            </div>
            <el-button text class="tool-btn" @click="goTo('/virtual-lab')">查看全部</el-button>
          </div>
          <div class="experiments-list">
            <div v-if="recentExperiments.length === 0" class="empty-experiments">
              <el-icon :size="48" class="empty-icon"><Reading /></el-icon>
              <p>还没有参与过实验</p>
              <el-button type="primary" @click="goTo('/virtual-lab')">去实验平台</el-button>
            </div>
            <div v-else class="experiment-items">
              <div v-for="(exp, idx) in recentExperiments" :key="idx" class="experiment-item" @click="goTo('/virtual-lab')">
                <div class="exp-icon" :class="getExpIconClass(exp.name)">
                  <component :is="getExpIcon(exp.name)" class="exp-svg-icon" />
                </div>
                <div class="exp-info">
                  <div class="exp-name">{{ exp.name }}</div>
                  <div class="exp-time">{{ formatTime(exp.time) }}</div>
                </div>
                <el-icon class="exp-arrow"><ArrowRight /></el-icon>
              </div>
            </div>
          </div>
        </article>

        <article class="panel panel-calendar">
          <div class="panel-head">
            <div>
              <h3>{{ calendarTitle }}</h3>
            </div>
            <div class="calendar-tools">
              <div class="calendar-legend">
                <span><i class="legend-dot"></i>活跃日</span>
                <span><i class="legend-today"></i>今天</span>
              </div>
              <div class="calendar-nav">
                <el-button text class="tool-btn" @click="goPrevMonth">上个月</el-button>
                <el-button text class="tool-btn" :disabled="!canGoNextMonth" @click="goNextMonth">下个月</el-button>
              </div>
            </div>
          </div>
          <div class="calendar-shell">
            <div class="weekday-row">
              <span v-for="item in weekdayLabels" :key="item">{{ item }}</span>
            </div>
            <div class="calendar-grid">
              <button
                v-for="day in calendarCells"
                :key="day.key"
                type="button"
                class="calendar-cell"
                :class="{
                  muted: !day.inMonth,
                  today: day.isToday,
                  active: day.isActive,
                  both: day.isToday && day.isActive
                }"
              >
                <span class="day-number">{{ day.label }}</span>
                <span v-if="day.isActive" class="activity-mark"></span>
              </button>
            </div>
          </div>
        </article>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import PreparationProjects from '../components/PreparationProjects.vue'
import * as echarts from 'echarts/core'
import { LineChart, RadarChart, PieChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, RadarComponent, GraphicComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
echarts.use([LineChart, RadarChart, PieChart, GridComponent, TooltipComponent, LegendComponent, RadarComponent, GraphicComponent, CanvasRenderer])
import { Reading, ArrowRight } from '@element-plus/icons-vue'
import {
  SortingIcon,
  NetworkIcon,
  DataStructureIcon,
  ProcessIcon,
  MemoryIcon,
  GraphIcon,
  CacheIcon,
  BinaryIcon
} from '../components/experiment-icons'

const router = useRouter()
const getCurrentUsername = () => {
  try {
    const info = JSON.parse(sessionStorage.getItem('userInfo') || '{}')
    return info.username || 'guest'
  } catch {
    return 'guest'
  }
}

// 获取或创建游客唯一ID
const getGuestId = () => {
  let guestId = localStorage.getItem('guestId')
  if (!guestId) {
    guestId = 'guest_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
    localStorage.setItem('guestId', guestId)
  }
  return guestId
}

// 用户隔离的存储键
const scopedKey = base => {
  const username = getCurrentUsername()
  // 如果是游客，使用唯一的guestId来隔离数据
  if (username === '游客' || username === 'guest') {
    return `${base}:${getGuestId()}`
  }
  return `${base}:${username}`
}

const trendRef = ref(null)
const radarRef = ref(null)
const donutRef = ref(null)
const monthCursor = ref(new Date(new Date().getFullYear(), new Date().getMonth(), 1))

let trendChart = null
let radarChart = null
let donutChart = null

const stats = ref({
  dialogues: 0,
  knowledge: 0,
  lesson_plans: 0
})

// 最近参与的实验
const recentExperiments = ref([])

const loadRecentExperiments = () => {
  const history = JSON.parse(localStorage.getItem(scopedKey('experimentHistory')) || '[]')
  recentExperiments.value = history.slice(0, 5)
}

const getExpIcon = (name) => {
  const iconMap = {
    '排序算法可视化': SortingIcon,
    '网络拓扑仿真': NetworkIcon,
    '数据结构可视化': DataStructureIcon,
    '进程调度模拟': ProcessIcon,
    '内存管理模拟': MemoryIcon,
    '图算法可视化': GraphIcon,
    '缓存替换模拟': CacheIcon,
    '进制转换练习': BinaryIcon
  }
  return iconMap[name] || Reading
}

const getExpIconClass = (name) => {
  const classMap = {
    '排序算法可视化': 'sorting',
    '网络拓扑仿真': 'network',
    '数据结构可视化': 'data',
    '进程调度模拟': 'process',
    '内存管理模拟': 'memory',
    '图算法可视化': 'graph',
    '缓存替换模拟': 'cache',
    '进制转换练习': 'binary'
  }
  return classMap[name] || 'default'
}

const formatTime = (timeStr) => {
  const date = new Date(timeStr)
  const now = new Date()
  const diff = now - date
  
  if (diff < 60000) return '刚刚'
  if (diff < 3600000) return `${Math.floor(diff / 60000)}分钟前`
  if (diff < 86400000) return `${Math.floor(diff / 3600000)}小时前`
  if (diff < 604800000) return `${Math.floor(diff / 86400000)}天前`
  
  return date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}

const today = new Date()
const todayKey = formatDateKey(today)

const trendDays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
const trendDialogue = [124, 168, 152, 210, 246, 188, 202]
const trendCourseware = [18, 24, 21, 33, 36, 28, 31]

const donutData = [
  { name: '华南', value: 318 },
  { name: '华东', value: 296 },
  { name: '华北', value: 220 },
  { name: '华中', value: 158 },
  { name: '西南', value: 146 },
  { name: '其他', value: 148 }
]

const activityDates = [
  '2026-01-08',
  '2026-01-15',
  '2026-01-22',
  '2026-02-03',
  '2026-02-12',
  '2026-02-19',
  '2026-03-04',
  '2026-03-09',
  '2026-03-18',
  '2026-03-25',
  '2026-04-02',
  '2026-04-03',
  '2026-04-05',
  '2026-04-08',
  '2026-04-09',
  '2026-04-12',
  '2026-04-15',
  '2026-04-17',
  '2026-04-18'
]

const weekdayLabels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const activeDateSet = new Set(activityDates)

function pad(value) {
  return String(value).padStart(2, '0')
}

function formatDateKey(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

const topRegionValue = computed(() => Math.max(...donutData.map(item => item.value)))
const totalUsers = computed(() => donutData.reduce((sum, item) => sum + item.value, 0))
const canGoNextMonth = computed(() => {
  const currentMonth = new Date(today.getFullYear(), today.getMonth(), 1).getTime()
  const viewedMonth = new Date(monthCursor.value.getFullYear(), monthCursor.value.getMonth(), 1).getTime()
  return viewedMonth < currentMonth
})

const summaryCards = computed(() => [
  {
    label: 'PPT生成数',
    value: `${stats.value.lesson_plans || 0}`,
    meta: 'AI生成',
    tag: '课件制作',
    tone: 'cyan'
  },
  {
    label: 'AI学习对话',
    value: `${stats.value.dialogues || 0}`,
    meta: '学生使用',
    tag: '智能辅导',
    tone: 'blue'
  },
  {
    label: '虚拟实验参与',
    value: '1,286',
    meta: '学生实践',
    tag: '互动学习',
    tone: 'amber'
  },
  {
    label: '教学案例库',
    value: `${stats.value.knowledge || 0}`,
    meta: '真实情境',
    tag: '案例教学',
    tone: 'sky'
  }
])

const calendarTitle = computed(() => `${monthCursor.value.getMonth() + 1} 月活跃日历`)

const calendarCells = computed(() => {
  const year = monthCursor.value.getFullYear()
  const month = monthCursor.value.getMonth()
  const firstDay = new Date(year, month, 1)
  const firstWeekday = (firstDay.getDay() + 6) % 7
  const startDate = new Date(year, month, 1 - firstWeekday)
  const cells = []

  for (let i = 0; i < 35; i += 1) {
    const current = new Date(startDate)
    current.setDate(startDate.getDate() + i)
    const key = formatDateKey(current)
    cells.push({
      key,
      label: current.getDate(),
      inMonth: current.getMonth() === month,
      isToday: key === todayKey,
      isActive: activeDateSet.has(key) && key <= todayKey
    })
  }

  return cells
})

const goTo = path => router.push(path)

const goPrevMonth = () => {
  monthCursor.value = new Date(monthCursor.value.getFullYear(), monthCursor.value.getMonth() - 1, 1)
}

const goNextMonth = () => {
  if (!canGoNextMonth.value) return
  monthCursor.value = new Date(monthCursor.value.getFullYear(), monthCursor.value.getMonth() + 1, 1)
}

const fetchStats = async () => {
  try {
    const userMetrics = JSON.parse(localStorage.getItem(scopedKey('userMetricsV1')) || '{"dialogues":0,"lesson_plans":0,"knowledge":0}')
    stats.value = {
      dialogues: Number(userMetrics.dialogues || 0),
      lesson_plans: Number(userMetrics.lesson_plans || 0),
      knowledge: Number(userMetrics.knowledge || 0)
    }
  } catch (error) {
    console.error('获取统计数据失败', error)
  }
}

const initTrendChart = () => {
  if (!trendRef.value) return
  trendChart = echarts.init(trendRef.value)
  trendChart.setOption({
    grid: { left: 24, right: 18, top: 28, bottom: 26, containLabel: true },
    tooltip: { trigger: 'axis' },
    legend: {
      top: 0,
      right: 0,
      itemWidth: 10,
      itemHeight: 10,
      textStyle: { color: '#5f7394' }
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: trendDays,
      axisLine: { lineStyle: { color: '#d9e6f7' } },
      axisLabel: { color: '#6c7fa0' }
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: 'rgba(100, 142, 199, 0.12)' } },
      axisLabel: { color: '#6c7fa0' }
    },
    series: [
      {
        name: '互动问答',
        type: 'line',
        smooth: true,
        data: trendDialogue,
        symbolSize: 7,
        lineStyle: { width: 3, color: '#3b82f6' },
        itemStyle: { color: '#3b82f6' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(59,130,246,0.34)' },
            { offset: 1, color: 'rgba(59,130,246,0.04)' }
          ])
        }
      },
      {
        name: '课件生成',
        type: 'line',
        smooth: true,
        data: trendCourseware,
        symbolSize: 7,
        lineStyle: { width: 3, color: '#f59e0b' },
        itemStyle: { color: '#f59e0b' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(245,158,11,0.28)' },
            { offset: 1, color: 'rgba(245,158,11,0.03)' }
          ])
        }
      }
    ]
  })
}

const initRadarChart = () => {
  if (!radarRef.value) return
  radarChart = echarts.init(radarRef.value)
  radarChart.setOption({
    radar: {
      radius: '66%',
      indicator: [
        { name: '课堂互动', max: 100 },
        { name: '内容清晰', max: 100 },
        { name: '课件质量', max: 100 },
        { name: '反馈速度', max: 100 },
        { name: '备课效率', max: 100 },
        { name: '使用便捷', max: 100 }
      ],
      splitNumber: 5,
      axisName: { color: '#617493', fontSize: 12 },
      splitLine: { lineStyle: { color: 'rgba(59, 130, 246, 0.2)' } },
      splitArea: {
        areaStyle: {
          color: [
            'rgba(59, 130, 246, 0.03)',
            'rgba(59, 130, 246, 0.05)',
            'rgba(59, 130, 246, 0.07)',
            'rgba(59, 130, 246, 0.09)',
            'rgba(59, 130, 246, 0.11)'
          ]
        }
      },
      axisLine: { lineStyle: { color: 'rgba(59, 130, 246, 0.24)' } }
    },
    series: [
      {
        type: 'radar',
        data: [
          {
            value: [88, 92, 84, 91, 86, 90],
            areaStyle: {
              color: new echarts.graphic.RadialGradient(0.5, 0.5, 1, [
                { offset: 0, color: 'rgba(59, 130, 246, 0.5)' },
                { offset: 1, color: 'rgba(59, 130, 246, 0.1)' }
              ])
            },
            lineStyle: { width: 2.6, color: '#3b82f6' },
            itemStyle: { color: '#3b82f6' },
            symbolSize: 6
          }
        ]
      }
    ]
  })
}

const initDonutChart = () => {
  if (!donutRef.value) return
  donutChart = echarts.init(donutRef.value)
  donutChart.setOption({
    tooltip: { trigger: 'item' },
    color: ['#2f74ff', '#4bb8ff', '#9ad6ff', '#ffb85b', '#71d4bf', '#d8e8ff'],
    series: [
      {
        type: 'pie',
        radius: ['56%', '78%'],
        center: ['50%', '48%'],
        label: { show: false },
        itemStyle: {
          borderRadius: 10,
          borderColor: '#fff',
          borderWidth: 4
        },
        emphasis: { scale: true, scaleSize: 10 },
        data: donutData
      }
    ],
    graphic: [
      {
        type: 'group',
        left: 'center',
        top: '39%',
        children: [
          {
            type: 'text',
            style: {
              text: `${totalUsers.value}`,
              textAlign: 'center',
              fill: '#1d3557',
              font: '700 28px sans-serif'
            }
          },
          {
            type: 'text',
            top: 34,
            style: {
              text: '用户总量',
              textAlign: 'center',
              fill: '#6c7fa0',
              font: '14px sans-serif'
            }
          }
        ]
      }
    ]
  })
}

const resizeCharts = () => {
  trendChart?.resize()
  radarChart?.resize()
  donutChart?.resize()
}

onMounted(async () => {
  await fetchStats()
  loadRecentExperiments()
  await nextTick()
  initTrendChart()
  initRadarChart()
  initDonutChart()
  window.addEventListener('resize', resizeCharts)
})

onUnmounted(() => {
  trendChart?.dispose()
  radarChart?.dispose()
  donutChart?.dispose()
  window.removeEventListener('resize', resizeCharts)
})
</script>

<style scoped>
.dashboard-page {
  --primary: #2f74ff;
  --primary-soft: #eaf2ff;
  --line: rgba(115, 147, 192, 0.18);
  --text-main: #22324d;
  --text-soft: #6f83a5;
  --panel-bg: rgba(255, 255, 255, 0.95);
  padding: 6px;
  color: var(--text-main);
}

.hero-card,
.panel {
  background: var(--panel-bg);
  border: 1px solid rgba(59, 130, 246, 0.2);
  box-shadow: 0 20px 50px rgba(59, 130, 246, 0.08);
  backdrop-filter: blur(14px);
}

.hero-card {
  display: grid;
  grid-template-columns: 1.2fr 1fr;
  gap: 22px;
  padding: 28px;
  border-radius: 28px;
  background:
    radial-gradient(circle at top left, rgba(59, 130, 246, 0.2), transparent 32%),
    radial-gradient(circle at right bottom, rgba(59, 130, 246, 0.12), transparent 26%),
    linear-gradient(135deg, rgba(255,255,255,0.97), rgba(239,246,255,0.95));
}

.hero-copy h1 {
  margin: 12px 0 12px;
  max-width: 620px;
  font-size: 34px;
  line-height: 1.22;
  letter-spacing: -0.02em;
}

.hero-copy p {
  margin: 0;
  max-width: 640px;
  color: var(--text-soft);
  font-size: 15px;
  line-height: 1.8;
}

.hero-badge {
  display: inline-flex;
  align-items: center;
  padding: 7px 14px;
  border-radius: 999px;
  background: rgba(59, 130, 246, 0.12);
  color: #3b82f6;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.hero-actions {
  display: flex;
  gap: 12px;
  margin-top: 22px;
}

.hero-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.metric-card {
  padding: 18px;
  border-radius: 22px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  min-height: 126px;
  box-shadow: inset 0 -22px 28px rgba(255, 255, 255, 0.15);
}

.metric-card.blue {
  background: linear-gradient(180deg, #dbeafe 0%, #bfdbfe 100%);
}

.metric-card.cyan {
  background: linear-gradient(180deg, #cffafe 0%, #a5f3fc 100%);
}

.metric-card.amber {
  background: linear-gradient(180deg, #fef3c7 0%, #fde68a 100%);
}

.metric-card.sky {
  background: linear-gradient(180deg, #e0f2fe 0%, #bae6fd 100%);
}

.metric-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.metric-label {
  font-size: 13px;
  color: #1e40af;
  font-weight: 700;
}

.metric-chip {
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.56);
  color: #2563eb;
  font-size: 11px;
  font-weight: 700;
}

.metric-value {
  margin-top: 18px;
  font-size: 34px;
  font-weight: 900;
  color: #1e3a8a;
}

.metric-meta {
  margin-top: 8px;
  font-size: 13px;
  color: #3b82f6;
}

.content-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(360px, 0.95fr);
  gap: 18px;
  margin-top: 18px;
  align-items: stretch;
}

.left-column {
  display: flex;
  flex-direction: column;
  gap: 18px;
  height: 100%;
}

.bottom-charts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  min-height: 360px;
}

.panel {
  border-radius: 26px;
  padding: 18px;
  box-sizing: border-box;
  overflow: hidden;
}

.panel-trend {
  flex: 1;
  min-height: 380px;
  display: flex;
  flex-direction: column;
}

.panel-trend .chart {
  flex: 1;
  min-height: 300px;
}

.panel-radar,
.panel-donut {
  min-height: 360px;
  display: flex;
  flex-direction: column;
}

.panel-radar .chart,
.panel-donut .chart {
  flex: 1 1 auto;
  min-height: 0;
}

.panel-calendar {
  flex: 1 1 auto;
  min-height: 430px;
  display: flex;
  flex-direction: column;
}

.panel-experiments {
  flex: 0 0 300px;
  min-height: 280px;
  display: flex;
  flex-direction: column;
}

/* 右侧列高度与左侧对齐 */
.right-column {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-height: 0;
}

.experiments-list {
  flex: 1;
  overflow-y: auto;
}

.empty-experiments {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  text-align: center;
}

.empty-icon {
  color: #3b82f6;
  margin-bottom: 15px;
}

.empty-experiments p {
  color: #64748b;
  margin-bottom: 15px;
}

.experiment-items {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.experiment-item {
  display: flex;
  align-items: center;
  padding: 12px 15px;
  background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
  border: 1px solid transparent;
}

.experiment-item:hover {
  background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%);
  border-color: #3b82f6;
  transform: translateX(5px);
}

.exp-icon {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 12px;
  color: white;
}

.exp-icon.sorting { background: linear-gradient(135deg, #93c5fd, #60a5fa); }
.exp-icon.network { background: linear-gradient(135deg, #93c5fd, #60a5fa); }
.exp-icon.data { background: linear-gradient(135deg, #93c5fd, #60a5fa); }
.exp-icon.process { background: linear-gradient(135deg, #93c5fd, #60a5fa); }
.exp-icon.memory { background: linear-gradient(135deg, #93c5fd, #60a5fa); }
.exp-icon.graph { background: linear-gradient(135deg, #93c5fd, #60a5fa); }
.exp-icon.cache { background: linear-gradient(135deg, #93c5fd, #60a5fa); }
.exp-icon.binary { background: linear-gradient(135deg, #93c5fd, #60a5fa); }
.exp-icon.default { background: linear-gradient(135deg, #93c5fd, #60a5fa); }

.exp-svg-icon {
  width: 28px;
  height: 28px;
}

.exp-info {
  flex: 1;
}

.exp-name {
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
}

.exp-time {
  font-size: 12px;
  color: #64748b;
  margin-top: 2px;
}

.exp-arrow {
  color: #94a3b8;
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.panel-head h3 {
  margin: 4px 0 0;
  font-size: 20px;
}

.eyebrow {
  margin: 0;
  color: #7d93b8;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.panel-note {
  color: var(--text-soft);
  font-size: 12px;
}

.calendar-tools {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.head-kpis {
  display: flex;
  gap: 10px;
}

.mini-kpi {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  padding: 8px 12px;
  border-radius: 16px;
  background: #f5f9ff;
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.04);
}

.mini-kpi strong {
  font-size: 18px;
  color: #1d3557;
}

.mini-kpi em {
  color: var(--text-soft);
  font-size: 12px;
  font-style: normal;
}

/* 用户统计 - 蓝紫渐变 */
.mini-kpi.kpi-users {
  background: linear-gradient(135deg, #e0e7ff 0%, #c7d2fe 100%);
  border-color: #a5b4fc;
}

.mini-kpi.kpi-users strong {
  color: #4f46e5;
}

.mini-kpi.kpi-users em {
  color: #6366f1;
}

/* 覆盖地区 - 青绿渐变 */
.mini-kpi.kpi-regions {
  background: linear-gradient(135deg, #d1fae5 0%, #a7f3d0 100%);
  border-color: #6ee7b7;
}

.mini-kpi.kpi-regions strong {
  color: #059669;
}

.mini-kpi.kpi-regions em {
  color: #10b981;
}

.calendar-nav {
  display: flex;
  gap: 8px;
}

.tool-btn {
  padding: 9px 14px;
  border-radius: 14px;
  background: #eff6ff;
  color: #3b82f6;
  box-shadow: inset 0 0 0 1px rgba(59, 130, 246, 0.3);
}

.tool-btn.primary {
  background: #dbeafe;
  color: #2563eb;
}

.chart {
  width: 100%;
}

.trend-chart {
  height: 320px;
}

.radar-chart {
  height: 300px;
}

.donut-chart {
  height: 220px;
  flex: 0 0 220px !important;
}

.region-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 6px;
  flex-shrink: 0;
}

.region-item {
  display: grid;
  grid-template-columns: 54px 1fr auto;
  align-items: center;
  gap: 10px;
}

.region-name,
.region-value {
  font-size: 13px;
}

.region-name {
  color: #48617f;
}

.region-bar {
  height: 8px;
  background: #eef4ff;
  border-radius: 999px;
  overflow: hidden;
}

.region-bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #5a93ff, #ffb35d);
}

.region-value {
  color: #1d3557;
}

.calendar-legend {
  display: flex;
  gap: 12px;
  color: var(--text-soft);
  font-size: 12px;
}

.calendar-legend span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.legend-dot,
.legend-today {
  width: 10px;
  height: 10px;
  border-radius: 999px;
}

.legend-dot {
  background: linear-gradient(180deg, #3b82f6, #2563eb);
}

.legend-today {
  background: #ff9a31;
}

.calendar-shell {
  padding: 4px 2px 2px;
  flex: 1;
  min-height: 0;
}

.weekday-row,
.calendar-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
}

.weekday-row {
  margin-bottom: 8px;
}

.weekday-row span {
  padding: 10px 0;
  text-align: center;
  color: #93a5bf;
  font-size: 13px;
}

.calendar-grid {
  gap: 7px;
}

.calendar-cell {
  position: relative;
  min-height: 56px;
  padding: 9px 8px 8px;
  border: 0;
  border-radius: 20px;
  background: linear-gradient(180deg, #fcfdff, #f4f8ff);
  color: #274267;
  text-align: left;
  box-shadow: inset 0 0 0 1px rgba(211, 224, 243, 0.9);
}

.calendar-cell.muted {
  opacity: 0.42;
}

.calendar-cell.today {
  background: linear-gradient(180deg, #fff0db, #ffd7a5);
  box-shadow: inset 0 0 0 1px rgba(255, 160, 56, 0.9);
}

.calendar-cell.active {
  background:
    radial-gradient(circle at 78% 24%, rgba(59, 130, 246, 0.24), transparent 26%),
    linear-gradient(180deg, #eff6ff, #dbeafe);
}

.calendar-cell.both {
  background:
    radial-gradient(circle at 78% 24%, rgba(255, 154, 49, 0.32), transparent 26%),
    linear-gradient(180deg, #fff0db, #ffd3a0);
  box-shadow:
    inset 0 0 0 2px rgba(255, 154, 49, 0.95),
    0 10px 24px rgba(255, 154, 49, 0.18);
}

.day-number {
  font-size: 17px;
  font-weight: 700;
}

.activity-mark {
  position: absolute;
  left: 10px;
  bottom: 10px;
  width: 11px;
  height: 11px;
  border-radius: 999px;
  background: linear-gradient(180deg, #3b82f6, #2563eb);
  box-shadow: 0 0 0 6px rgba(59, 130, 246, 0.14);
}

:deep(.el-progress-bar__outer) {
  background: #eaf1fb;
}

:deep(.el-progress-bar__inner) {
  background: linear-gradient(90deg, #5a90ff, #78c1ff);
}

@media (max-width: 1280px) {
  .hero-card {
    grid-template-columns: 1fr;
  }

  .content-grid {
    grid-template-columns: 1fr;
  }

  .left-column,
  .right-column {
    width: 100%;
  }
}

@media (max-width: 768px) {
  .dashboard-page {
    padding: 0;
  }

  .hero-card,
  .panel {
    border-radius: 22px;
  }

  .hero-card {
    padding: 20px;
  }

  .hero-copy h1 {
    font-size: 26px;
  }

  .hero-stats {
    grid-template-columns: 1fr;
  }

  .content-grid {
    grid-template-columns: 1fr;
  }

  .bottom-charts {
    grid-template-columns: 1fr;
  }

  .panel-radar,
  .panel-donut,
  .panel-calendar {
    min-height: auto;
  }

  .trend-chart,
  .radar-chart,
  .donut-chart {
    height: 300px;
  }

  .calendar-tools {
    width: 100%;
    flex-direction: column;
  }
}
</style>
