<template>
  <div class="virtual-lab workspace-page">
    <!-- 实验选择页面 -->
    <div v-if="!currentExperiment" class="experiment-selection">
      <div class="page-intro">
        <div><h1>在动手中理解知识</h1><p>八个计算机基础实验，用可视化探索算法与系统的运行方式。</p></div>
      </div>
      <div class="lab-filters"><el-segmented v-model="difficultyFilter" :options="['全部', '入门', '中等', '进阶']" /><el-input v-model="searchTerm" clearable placeholder="搜索实验…" aria-label="搜索实验" :prefix-icon="Search" /></div>

      <!-- 实验卡片网格 -->
      <div class="experiment-grid">
        <button
          v-for="exp in filteredExperiments"
          :key="exp.id"
          type="button"
          class="experiment-card"
          @click="selectExperiment(exp.id)"
        >
          <div class="card-top">
          <div class="card-icon">
            <component :is="exp.iconComponent" class="exp-svg-icon" />
          </div>
          <span class="difficulty">{{ exp.difficultyText }}</span>
          </div>
          <h3>{{ exp.name }}</h3>
          <p>{{ exp.description }}</p>
          <span class="experiment-enter">进入实验<el-icon><ArrowRight /></el-icon></span>
        </button>
      </div>
      <div v-if="!filteredExperiments.length" class="quiet-empty"><el-icon><Search /></el-icon><h3>没有匹配的实验</h3><p>试试其他关键词或难度。</p><el-button text @click="searchTerm = ''; difficultyFilter = '全部'">清除筛选</el-button></div>
    </div>

    <!-- 排序算法实验 -->
    <SortingExperiment 
      v-if="currentExperiment === 'sorting'"
      @back="backToSelection"
      @complete="recordExperiment('排序算法可视化')"
    />

    <!-- 网络拓扑实验 -->
    <NetworkExperiment 
      v-if="currentExperiment === 'network'"
      @back="backToSelection"
      @complete="recordExperiment('网络拓扑仿真')"
    />

    <!-- 数据结构实验 -->
    <DataStructureExperiment 
      v-if="currentExperiment === 'datastructure'"
      @back="backToSelection"
      @complete="recordExperiment('数据结构可视化')"
    />

    <!-- 进程调度实验 -->
    <ProcessExperiment 
      v-if="currentExperiment === 'process'"
      @back="backToSelection"
      @complete="recordExperiment('进程调度模拟')"
    />

    <!-- 内存管理实验 -->
    <MemoryExperiment 
      v-if="currentExperiment === 'memory'"
      @back="backToSelection"
      @complete="recordExperiment('内存管理模拟')"
    />

    <!-- 图算法实验 -->
    <GraphExperiment 
      v-if="currentExperiment === 'graph'"
      @back="backToSelection"
      @complete="recordExperiment('图算法可视化')"
    />

    <!-- 缓存替换实验 -->
    <CacheExperiment 
      v-if="currentExperiment === 'cache'"
      @back="backToSelection"
      @complete="recordExperiment('缓存替换模拟')"
    />

    <!-- 进制转换实验 -->
    <BinaryExperiment 
      v-if="currentExperiment === 'binary'"
      @back="backToSelection"
      @complete="recordExperiment('进制转换练习')"
    />
  </div>
</template>

<script setup>
import { computed, defineAsyncComponent, nextTick, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search, ArrowRight } from '@element-plus/icons-vue'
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
const SortingExperiment = defineAsyncComponent(() => import('./experiments/SortingExperiment.vue'))
const NetworkExperiment = defineAsyncComponent(() => import('./experiments/NetworkExperiment.vue'))
const DataStructureExperiment = defineAsyncComponent(() => import('./experiments/DataStructureExperiment.vue'))
const ProcessExperiment = defineAsyncComponent(() => import('./experiments/ProcessExperiment.vue'))
const MemoryExperiment = defineAsyncComponent(() => import('./experiments/MemoryExperiment.vue'))
const GraphExperiment = defineAsyncComponent(() => import('./experiments/GraphExperiment.vue'))
const CacheExperiment = defineAsyncComponent(() => import('./experiments/CacheExperiment.vue'))
const BinaryExperiment = defineAsyncComponent(() => import('./experiments/BinaryExperiment.vue'))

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
const getStorageKey = (base) => {
  const username = getCurrentUsername()
  // 如果是游客，使用唯一的guestId来隔离数据
  if (username === '游客' || username === 'guest') {
    return `${base}:${getGuestId()}`
  }
  return `${base}:${username}`
}
const EXP_HISTORY_KEY = getStorageKey('experimentHistory')

// 实验列表
const experiments = [
  {
    id: 'sorting',
    name: '排序算法可视化',
    description: '动态演示各种排序算法的执行过程',
    iconComponent: SortingIcon,
    difficulty: 'warning',
    difficultyText: '中等'
  },
  {
    id: 'network',
    name: '网络拓扑仿真',
    description: '模拟计算机网络设备连接与数据传输',
    iconComponent: NetworkIcon,
    difficulty: 'success',
    difficultyText: '入门'
  },
  {
    id: 'datastructure',
    name: '数据结构可视化',
    description: '交互式学习栈、队列、树等数据结构',
    iconComponent: DataStructureIcon,
    difficulty: 'warning',
    difficultyText: '中等'
  },
  {
    id: 'process',
    name: '进程调度模拟',
    description: '模拟操作系统进程调度算法',
    iconComponent: ProcessIcon,
    difficulty: 'danger',
    difficultyText: '进阶'
  },
  {
    id: 'memory',
    name: '内存管理模拟',
    description: '模拟内存分配与回收算法',
    iconComponent: MemoryIcon,
    difficulty: 'warning',
    difficultyText: '中等'
  },
  {
    id: 'graph',
    name: '图算法可视化',
    description: '可视化图的遍历和最短路径算法',
    iconComponent: GraphIcon,
    difficulty: 'danger',
    difficultyText: '进阶'
  },
  {
    id: 'cache',
    name: '缓存替换模拟',
    description: '模拟CPU缓存替换策略',
    iconComponent: CacheIcon,
    difficulty: 'warning',
    difficultyText: '中等'
  },
  {
    id: 'binary',
    name: '进制转换练习',
    description: '交互式学习二进制、十进制、十六进制转换',
    iconComponent: BinaryIcon,
    difficulty: 'success',
    difficultyText: '入门'
  }
]

const router = useRouter(), route = useRoute()
const requestedExperiment = String(route.query.experiment || '')
const currentExperiment = ref(experiments.some(item => item.id === requestedExperiment) ? requestedExperiment : '')
const difficultyFilter = ref('全部')
const searchTerm = ref('')
const filteredExperiments = computed(() => experiments.filter(item => (difficultyFilter.value === '全部' || item.difficultyText === difficultyFilter.value) && (item.name + item.description).toLowerCase().includes(searchTerm.value.trim().toLowerCase())))
nextTick(() => document.querySelector('.main-content')?.scrollTo({ top: 0 }))

const selectExperiment = (id) => {
  if (!experiments.some(item => item.id === id)) return
  router.replace({ path: '/virtual-lab', query: { experiment: id } })
}

const backToSelection = () => {
  router.replace('/virtual-lab')
}

// 记录实验历史
const recordExperiment = (experimentName) => {
  try {
    const saved = JSON.parse(localStorage.getItem(EXP_HISTORY_KEY) || '[]')
    const history = Array.isArray(saved) ? saved.filter(item => item && typeof item.name === 'string') : []
    history.unshift({ id: currentExperiment.value, name: experimentName, time: new Date().toISOString() })
    localStorage.setItem(EXP_HISTORY_KEY, JSON.stringify(history.slice(0, 10)))
  } catch { /* A full or invalid browser history must not interrupt the experiment. */ }
}

</script>

<style scoped src="../styles/laboratory.css"></style>
