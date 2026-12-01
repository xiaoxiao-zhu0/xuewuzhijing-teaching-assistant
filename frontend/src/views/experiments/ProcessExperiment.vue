<!-- 本实验页面由AI辅助生成 -->
<template>
  <div class="experiment-fullpage">
    <div class="back-nav">
      <el-button text @click="$emit('back')">
        <el-icon><ArrowLeft /></el-icon> 返回实验列表
      </el-button>
    </div>

    <div class="knowledge-section">
      <h2><el-icon :size="28" class="section-icon"><Timer /></el-icon>进程调度基础</h2>
      <div class="knowledge-content">
        <div class="knowledge-text">
          <h3>什么是进程调度？</h3>
          <p>进程调度是操作系统核心功能之一，负责决定哪个进程获得CPU执行时间。合理的调度算法能提高系统效率和响应速度。</p>
          <h3>常见调度算法</h3>
          <ul>
            <li><strong>FCFS（先来先服务）</strong>：按到达顺序执行，简单但可能导致长作业等待</li>
            <li><strong>SJF（短作业优先）</strong>：优先执行执行时间短的进程，提高吞吐量</li>
            <li><strong>RR（时间片轮转）</strong>：每个进程执行固定时间片，公平分配CPU</li>
            <li><strong>优先级调度</strong>：根据优先级选择进程，重要任务优先</li>
          </ul>
        </div>
        <div class="knowledge-visual">
          <h4>进程状态转换</h4>
          <div class="state-diagram">
            <div class="state-box">新建</div>
            <div class="state-arrow">→</div>
            <div class="state-box ready">就绪</div>
            <div class="state-arrow">↔</div>
            <div class="state-box running">运行</div>
            <div class="state-arrow">→</div>
            <div class="state-box terminated">终止</div>
          </div>
        </div>
      </div>
    </div>

    <div class="experiment-section">
      <h2><el-icon :size="28" class="section-icon"><Mouse /></el-icon>进程调度模拟</h2>
      
      <div class="scheduler-controls">
        <el-select v-model="schedulingAlgorithm" placeholder="选择调度算法" style="width: 180px;">
          <el-option label="先来先服务 (FCFS)" value="fcfs" />
          <el-option label="短作业优先 (SJF)" value="sjf" />
          <el-option label="时间片轮转 (RR)" value="rr" />
          <el-option label="优先级调度" value="priority" />
        </el-select>
        <el-input-number v-if="schedulingAlgorithm === 'rr'" v-model="timeQuantum" :min="1" :max="10" label="时间片" style="margin-left: 10px;" />
        <el-button type="primary" @click="addProcess" style="margin-left: 10px;">添加进程</el-button>
        <el-button type="success" @click="startSimulation" :disabled="processes.length === 0 || isSimulating">开始模拟</el-button>
        <el-button @click="resetSimulation">重置</el-button>
      </div>

      <div class="process-table">
        <el-table :data="processes" style="width: 100%">
          <el-table-column prop="id" label="进程ID" width="100" />
          <el-table-column prop="arrivalTime" label="到达时间" width="120" />
          <el-table-column prop="burstTime" label="执行时间" width="120" />
          <el-table-column v-if="schedulingAlgorithm === 'priority'" prop="priority" label="优先级" width="100" />
          <el-table-column prop="status" label="状态" width="120">
            <template #default="scope">
              <el-tag :type="getStatusType(scope.row.status)">{{ scope.row.status }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="remainingTime" label="剩余时间" width="120" />
          <el-table-column label="操作" width="100">
            <template #default="scope">
              <el-button type="danger" size="small" @click="removeProcess(scope.row.id)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div class="simulation-visualization">
        <div class="cpu-section">
          <h4>CPU执行</h4>
          <div class="cpu-box" :class="{ busy: currentProcess }">
            <div v-if="currentProcess" class="running-process">
              <div class="process-id">{{ currentProcess.id }}</div>
              <div class="process-time">剩余: {{ currentProcess.remainingTime }}</div>
            </div>
            <div v-else class="idle-text">空闲</div>
          </div>
          <div class="timer">系统时间: {{ systemTime }}</div>
        </div>

        <div class="queues-section">
          <div class="queue-box">
            <h4>就绪队列</h4>
            <div class="queue-visual">
              <div v-for="p in readyQueue" :key="p.id" class="queue-process" :class="{ 'next-process': readyQueue[0]?.id === p.id }">
                {{ p.id }}
              </div>
              <div v-if="readyQueue.length === 0" class="empty-queue">空</div>
            </div>
          </div>

          <div class="queue-box">
            <h4>已完成</h4>
            <div class="completed-list">
              <div v-for="p in completedProcesses" :key="p.id" class="completed-process">
                {{ p.id }} ({{ p.completionTime }})
              </div>
              <div v-if="completedProcesses.length === 0" class="empty-queue">无</div>
            </div>
          </div>
        </div>
      </div>

      <div class="statistics" v-if="completedProcesses.length > 0">
        <h4>统计信息</h4>
        <div class="stats-grid">
          <div class="stat-box">
            <div class="stat-label">平均等待时间</div>
            <div class="stat-value">{{ avgWaitingTime.toFixed(2) }}</div>
          </div>
          <div class="stat-box">
            <div class="stat-label">平均周转时间</div>
            <div class="stat-value">{{ avgTurnaroundTime.toFixed(2) }}</div>
          </div>
          <div class="stat-box">
            <div class="stat-label">CPU利用率</div>
            <div class="stat-value">{{ cpuUtilization.toFixed(1) }}%</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onUnmounted } from 'vue'
import { ArrowLeft, Timer, Mouse } from '@element-plus/icons-vue'

const emit = defineEmits(['back', 'complete'])

// 组件卸载时清理定时器，防止内存泄漏
onUnmounted(() => {
  if (simulationInterval.value) {
    clearInterval(simulationInterval.value)
    simulationInterval.value = null
  }
})

const schedulingAlgorithm = ref('fcfs')
const timeQuantum = ref(3)
const processes = ref([])
const readyQueue = ref([])
const completedProcesses = ref([])
const currentProcess = ref(null)
const systemTime = ref(0)
const isSimulating = ref(false)
const simulationInterval = ref(null)

let processIdCounter = 1

const addProcess = () => {
  const burstTime = Math.floor(Math.random() * 8) + 2
  const arrivalTime = Math.floor(Math.random() * 5)
  const priority = Math.floor(Math.random() * 5) + 1
  
  processes.value.push({
    id: `P${processIdCounter++}`,
    arrivalTime,
    burstTime,
    remainingTime: burstTime,
    priority,
    status: '就绪',
    startTime: null,
    completionTime: null,
    waitingTime: 0
  })
  updateReadyQueue()
}

const removeProcess = (id) => {
  processes.value = processes.value.filter(p => p.id !== id)
  updateReadyQueue()
}

const resetSimulation = () => {
  stopSimulation()
  processes.value = []
  readyQueue.value = []
  completedProcesses.value = []
  currentProcess.value = null
  systemTime.value = 0
  processIdCounter = 1
}

const updateReadyQueue = () => {
  readyQueue.value = processes.value
    .filter(p => p.status === '就绪' || p.status === '等待')
    .sort((a, b) => {
      if (schedulingAlgorithm.value === 'sjf') return a.burstTime - b.burstTime
      if (schedulingAlgorithm.value === 'priority') return a.priority - b.priority
      return a.arrivalTime - b.arrivalTime
    })
}

const getStatusType = (status) => {
  const types = { '就绪': 'info', '运行': 'success', '等待': 'warning', '完成': '' }
  return types[status] || 'info'
}

const startSimulation = async () => {
  isSimulating.value = true
  systemTime.value = 0
  
  // 重置所有进程状态
  processes.value.forEach(p => {
    p.remainingTime = p.burstTime
    p.status = p.arrivalTime <= 0 ? '就绪' : '等待'
    p.startTime = null
    p.completionTime = null
    p.waitingTime = 0
  })
  completedProcesses.value = []
  currentProcess.value = null
  updateReadyQueue()
  
  simulationInterval.value = setInterval(simulationStep, 1000)
}

const stopSimulation = () => {
  if (simulationInterval.value) {
    clearInterval(simulationInterval.value)
    simulationInterval.value = null
  }
  isSimulating.value = false
}

const simulationStep = () => {
  systemTime.value++
  
  // 检查新到达的进程
  processes.value.forEach(p => {
    if (p.status === '等待' && p.arrivalTime <= systemTime.value) {
      p.status = '就绪'
    }
    if (p.status === '就绪' || p.status === '等待') {
      p.waitingTime++
    }
  })
  
  updateReadyQueue()
  
  // 如果当前没有运行的进程，从就绪队列取一个
  if (!currentProcess.value && readyQueue.value.length > 0) {
    currentProcess.value = readyQueue.value.shift()
    currentProcess.value.status = '运行'
    if (currentProcess.value.startTime === null) {
      currentProcess.value.startTime = systemTime.value
    }
  }
  
  // 执行当前进程
  if (currentProcess.value) {
    currentProcess.value.remainingTime--
    
    // 检查是否完成
    if (currentProcess.value.remainingTime <= 0) {
      currentProcess.value.status = '完成'
      currentProcess.value.completionTime = systemTime.value
      completedProcesses.value.push(currentProcess.value)
      currentProcess.value = null
      emit('complete')
      
      // 检查是否所有进程都完成
      if (completedProcesses.value.length === processes.value.length) {
        stopSimulation()
      }
    } else if (schedulingAlgorithm.value === 'rr') {
      // 时间片轮转：检查是否需要切换
      const executedTime = systemTime.value - currentProcess.value.startTime
      if (executedTime % timeQuantum.value === 0) {
        currentProcess.value.status = '就绪'
        readyQueue.value.push(currentProcess.value)
        currentProcess.value = null
      }
    }
  }
}

const avgWaitingTime = computed(() => {
  if (completedProcesses.value.length === 0) return 0
  return completedProcesses.value.reduce((sum, p) => sum + p.waitingTime, 0) / completedProcesses.value.length
})

const avgTurnaroundTime = computed(() => {
  if (completedProcesses.value.length === 0) return 0
  return completedProcesses.value.reduce((sum, p) => sum + (p.completionTime - p.arrivalTime), 0) / completedProcesses.value.length
})

const cpuUtilization = computed(() => {
  if (systemTime.value === 0) return 0
  const busyTime = completedProcesses.value.reduce((sum, p) => sum + p.burstTime, 0)
  return (busyTime / systemTime.value) * 100
})
</script>

<style scoped>
.experiment-fullpage { max-width: 1200px; margin: 0 auto; }
.back-nav { margin-bottom: 20px; }
.knowledge-section { background: white; border-radius: 16px; padding: 30px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.knowledge-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.section-icon { color: #22c55e; }
.knowledge-content { display: grid; grid-template-columns: 2fr 1fr; gap: 30px; }
.knowledge-text h3 { font-size: 16px; color: #22c55e; margin: 20px 0 10px; }
.knowledge-text h3:first-child { margin-top: 0; }
.knowledge-text p { font-size: 14px; color: #64748b; line-height: 1.8; margin-bottom: 15px; }
.knowledge-text ul { padding-left: 20px; color: #64748b; line-height: 2; }
.knowledge-visual { background: #f8fafc; border-radius: 12px; padding: 20px; }
.knowledge-visual h4 { font-size: 14px; color: #1e293b; margin-bottom: 15px; text-align: center; }
.state-diagram { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.state-box { padding: 10px 20px; border-radius: 8px; background: #e2e8f0; font-size: 13px; }
.state-box.ready { background: #22c55e; color: white; }
.state-box.running { background: #f59e0b; color: white; }
.state-box.terminated { background: #64748b; color: white; }
.state-arrow { font-size: 20px; color: #22c55e; }
.experiment-section { background: white; border-radius: 16px; padding: 30px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.experiment-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.scheduler-controls { display: flex; align-items: center; margin-bottom: 20px; flex-wrap: wrap; gap: 10px; }
.process-table { margin-bottom: 30px; }
.simulation-visualization { display: grid; grid-template-columns: 1fr 2fr; gap: 24px; }
.cpu-section { background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; padding: 20px; text-align: center; }
.cpu-section h4 { font-size: 16px; color: #1e293b; margin-bottom: 15px; }
.cpu-box { width: 120px; height: 120px; border-radius: 50%; background: #e2e8f0; margin: 0 auto 15px; display: flex; align-items: center; justify-content: center; transition: all 0.3s; }
.cpu-box.busy { background: #22c55e; }
.running-process { text-align: center; color: white; }
.process-id { font-size: 24px; font-weight: bold; }
.process-time { font-size: 12px; margin-top: 5px; }
.idle-text { color: #64748b; font-size: 18px; }
.timer { font-size: 14px; color: #64748b; }
.queues-section { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
.queue-box { background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; padding: 20px; }
.queue-box h4 { font-size: 14px; color: #1e293b; margin-bottom: 15px; }
.queue-visual { display: flex; flex-wrap: wrap; gap: 8px; min-height: 50px; }
.queue-process { width: 40px; height: 40px; background: #22c55e; color: white; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-weight: bold; }
.queue-process.next-process { animation: pulse 1s infinite; }
@keyframes pulse { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.1); } }
.completed-list { display: flex; flex-wrap: wrap; gap: 8px; }
.completed-process { background: #64748b; color: white; padding: 5px 10px; border-radius: 4px; font-size: 12px; }
.empty-queue { color: #94a3b8; font-style: italic; }
.statistics { margin-top: 30px; padding: 20px; background: #f8fafc; border-radius: 12px; }
.statistics h4 { font-size: 16px; color: #1e293b; margin-bottom: 15px; }
.stats-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; }
.stat-box { background: white; padding: 15px; border-radius: 8px; text-align: center; }
.stat-label { font-size: 12px; color: #64748b; margin-bottom: 5px; }
.stat-value { font-size: 24px; font-weight: bold; color: #22c55e; }
@media (max-width: 1200px) {
  .knowledge-content, .simulation-visualization { grid-template-columns: 1fr; }
  .queues-section { grid-template-columns: 1fr; }
}
</style>
