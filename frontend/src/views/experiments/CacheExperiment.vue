<!-- 本实验页面由AI辅助生成 -->
<template>
  <div class="experiment-fullpage">
    <div class="back-nav">
      <el-button text @click="$emit('back')">
        <el-icon><ArrowLeft /></el-icon> 返回实验列表
      </el-button>
    </div>

    <div class="knowledge-section">
      <h2><el-icon :size="28" class="section-icon"><Cpu /></el-icon>缓存替换策略</h2>
      <div class="knowledge-content">
        <div class="knowledge-text">
          <h3>什么是CPU缓存？</h3>
          <p>CPU缓存是位于CPU和主内存之间的高速存储器，用于存储最近访问的数据，减少CPU访问主内存的次数，提高系统性能。</p>
          <h3>缓存替换算法</h3>
          <ul>
            <li><strong>FIFO（先进先出）</strong>：最先进入缓存的数据最先被淘汰</li>
            <li><strong>LRU（最近最少使用）</strong>：淘汰最长时间未被访问的数据</li>
            <li><strong>LFU（最少使用）</strong>：淘汰访问次数最少的数据</li>
          </ul>
          <h3>缓存命中与缺失</h3>
          <p>缓存命中：需要的数据在缓存中<br>缓存缺失：需要的数据不在缓存中，需要从主存加载</p>
        </div>
        <div class="knowledge-visual">
          <h4>缓存层次结构</h4>
          <div class="cache-hierarchy">
            <div class="cache-level l1">L1 缓存<br><small>最快最小</small></div>
            <div class="hierarchy-arrow">↓</div>
            <div class="cache-level l2">L2 缓存</div>
            <div class="hierarchy-arrow">↓</div>
            <div class="cache-level l3">L3 缓存</div>
            <div class="hierarchy-arrow">↓</div>
            <div class="cache-level ram">主内存<br><small>最慢最大</small></div>
          </div>
        </div>
      </div>
    </div>

    <div class="experiment-section">
      <h2><el-icon :size="28" class="section-icon"><Mouse /></el-icon>缓存替换模拟</h2>
      
      <div class="cache-controls">
        <el-select v-model="replacementPolicy" :disabled="isRunning" placeholder="选择替换策略" style="width: 180px;">
          <el-option label="FIFO (先进先出)" value="fifo" />
          <el-option label="LRU (最近最少使用)" value="lru" />
          <el-option label="LFU (最少使用)" value="lfu" />
        </el-select>
        <el-input-number v-model="cacheSize" :disabled="isRunning" :min="2" :max="8" label="缓存大小" style="margin-left: 10px;" />
        <el-input v-model="accessSequence" :disabled="isRunning" placeholder="输入访问序列 (如: 1,2,3,4,1,2)" style="width: 250px; margin-left: 10px;" />
        <el-button type="primary" @click="startSimulation" :disabled="isRunning" style="margin-left: 10px;">开始模拟</el-button>
        <el-button :disabled="isRunning" @click="generateRandomSequence">随机序列</el-button>
        <el-button @click="resetSimulation">重置</el-button>
      </div>

      <div class="cache-visualization">
        <div class="cache-container">
          <h4>缓存状态 (大小: {{ cacheSize }})</h4>
          <div class="cache-slots">
            <div 
              v-for="(slot, index) in cacheSlots" 
              :key="index"
              class="cache-slot"
              :class="{ 
                occupied: slot.data !== null, 
                hit: slot.status === 'hit', 
                miss: slot.status === 'miss',
                'new-entry': slot.isNew
              }"
            >
              <div class="slot-index">{{ index }}</div>
              <div class="slot-data" v-if="slot.data !== null">
                <div class="data-value">{{ slot.data }}</div>
                <div class="data-info" v-if="replacementPolicy === 'lfu'">访问: {{ slot.frequency }}次</div>
              </div>
              <div class="slot-empty" v-else>空</div>
            </div>
          </div>
        </div>

        <div class="access-visualization">
          <h4>访问序列</h4>
          <div class="sequence-display">
            <div 
              v-for="(item, idx) in sequenceArray" 
              :key="idx"
              class="sequence-item"
              :class="{ 
                current: idx === currentIndex, 
                processed: idx < currentIndex,
                'future': idx > currentIndex 
              }"
            >
              {{ item }}
            </div>
          </div>
          
          <div class="current-access" v-if="currentAccess !== null">
            <div class="access-info">
              <span class="access-label">当前访问:</span>
              <span class="access-value">{{ currentAccess }}</span>
              <el-tag :type="currentStatus === 'hit' ? 'success' : 'danger'" size="small" style="margin-left: 10px;">
                {{ currentStatus === 'hit' ? '命中' : '缺失' }}
              </el-tag>
            </div>
          </div>
        </div>
      </div>

      <div class="cache-statistics">
        <div class="stat-box">
          <div class="stat-label">总访问次数</div>
          <div class="stat-value">{{ totalAccesses }}</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">缓存命中</div>
          <div class="stat-value hit">{{ cacheHits }}</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">缓存缺失</div>
          <div class="stat-value miss">{{ cacheMisses }}</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">命中率</div>
          <div class="stat-value">{{ hitRate }}%</div>
        </div>
      </div>

      <div class="simulation-log">
        <h4>模拟日志</h4>
        <div class="log-container">
          <div v-for="(log, idx) in simulationLogs" :key="idx" class="log-item" :class="log.type">
            {{ log.message }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { ArrowLeft, Cpu, Mouse } from '@element-plus/icons-vue'

const emit = defineEmits(['back', 'complete'])

const replacementPolicy = ref('fifo')
const cacheSize = ref(4)
const accessSequence = ref('1,2,3,4,1,2,5,1,2,3,4,5')
const cacheSlots = ref([])
const sequenceArray = ref([])
const currentIndex = ref(-1)
const currentAccess = ref(null)
const currentStatus = ref('')
const isRunning = ref(false)
let runVersion = 0
onUnmounted(() => { runVersion++ })
const cacheHits = ref(0)
const cacheMisses = ref(0)
const simulationLogs = ref([])

const totalAccesses = computed(() => cacheHits.value + cacheMisses.value)
const hitRate = computed(() => {
  if (totalAccesses.value === 0) return 0
  return ((cacheHits.value / totalAccesses.value) * 100).toFixed(1)
})

const generateRandomSequence = () => {
  const length = Math.floor(Math.random() * 10) + 10
  const seq = []
  for (let i = 0; i < length; i++) {
    seq.push(Math.floor(Math.random() * 8) + 1)
  }
  accessSequence.value = seq.join(',')
}

const resetSimulation = () => {
  runVersion++
  cacheSlots.value = Array(cacheSize.value).fill(null).map((_, i) => ({
    index: i,
    data: null,
    status: null,
    isNew: false,
    frequency: 0,
    lastAccess: -1,
    entryTime: -1
  }))
  sequenceArray.value = accessSequence.value.split(',').map(s => parseInt(s.trim())).filter(n => !isNaN(n))
  currentIndex.value = -1
  currentAccess.value = null
  currentStatus.value = ''
  cacheHits.value = 0
  cacheMisses.value = 0
  simulationLogs.value = []
  isRunning.value = false
}

const startSimulation = async () => {
  if (isRunning.value) return
  resetSimulation()
  if (!sequenceArray.value.length || sequenceArray.value.length > 200) { ElMessage.warning('请输入 1 至 200 个有效访问编号'); return }
  const version = runVersion
  isRunning.value = true
  
  for (let i = 0; i < sequenceArray.value.length; i++) {
    currentIndex.value = i
    const data = sequenceArray.value[i]
    currentAccess.value = data
    
    // 清除之前的状态
    cacheSlots.value.forEach(slot => {
      slot.status = null
      slot.isNew = false
    })
    
    await new Promise(r => setTimeout(r, 800))
    if (version !== runVersion) return
    
    // 检查是否在缓存中
    const existingSlot = cacheSlots.value.find(slot => slot.data === data)
    
    if (existingSlot) {
      // 缓存命中
      existingSlot.status = 'hit'
      existingSlot.frequency++
      existingSlot.lastAccess = i
      cacheHits.value++
      currentStatus.value = 'hit'
      simulationLogs.value.unshift({ type: 'hit', message: `访问 ${data}: 命中` })
    } else {
      // 缓存缺失
      cacheMisses.value++
      currentStatus.value = 'miss'
      
      // 查找空槽
      const emptySlot = cacheSlots.value.find(slot => slot.data === null)
      
      if (emptySlot) {
        // 有空槽，直接放入
        emptySlot.data = data
        emptySlot.status = 'miss'
        emptySlot.isNew = true
        emptySlot.frequency = 1
        emptySlot.lastAccess = i
        emptySlot.entryTime = i
        simulationLogs.value.unshift({ type: 'miss', message: `访问 ${data}: 缺失，放入空槽 ${emptySlot.index}` })
      } else {
        // 需要替换
        let replaceIndex = -1
        
        if (replacementPolicy.value === 'fifo') {
          // FIFO: 替换最早进入的
          replaceIndex = cacheSlots.value.reduce((minIdx, slot, idx) => 
            slot.entryTime < cacheSlots.value[minIdx].entryTime ? idx : minIdx, 0)
        } else if (replacementPolicy.value === 'lru') {
          // LRU: 替换最久未访问的
          replaceIndex = cacheSlots.value.reduce((minIdx, slot, idx) => 
            slot.lastAccess < cacheSlots.value[minIdx].lastAccess ? idx : minIdx, 0)
        } else if (replacementPolicy.value === 'lfu') {
          // LFU: 替换访问次数最少的
          replaceIndex = cacheSlots.value.reduce((minIdx, slot, idx) => 
            slot.frequency < cacheSlots.value[minIdx].frequency ? idx : minIdx, 0)
        }
        
        const replacedData = cacheSlots.value[replaceIndex].data
        cacheSlots.value[replaceIndex].data = data
        cacheSlots.value[replaceIndex].status = 'miss'
        cacheSlots.value[replaceIndex].isNew = true
        cacheSlots.value[replaceIndex].frequency = 1
        cacheSlots.value[replaceIndex].lastAccess = i
        cacheSlots.value[replaceIndex].entryTime = i
        
        simulationLogs.value.unshift({ 
          type: 'miss', 
          message: `访问 ${data}: 缺失，替换槽 ${replaceIndex} 中的 ${replacedData}` 
        })
      }
    }
    
    await new Promise(r => setTimeout(r, 500))
    if (version !== runVersion) return
  }
  
  isRunning.value = false
  emit('complete')
}

// 初始化
resetSimulation()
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
.cache-hierarchy { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.cache-level { padding: 12px 30px; border-radius: 8px; text-align: center; color: white; font-weight: bold; }
.cache-level.l1 { background: #22c55e; }
.cache-level.l2 { background: #3b82f6; }
.cache-level.l3 { background: #8b5cf6; }
.cache-level.ram { background: #64748b; }
.hierarchy-arrow { color: #94a3b8; font-size: 20px; }
.experiment-section { background: white; border-radius: 16px; padding: 30px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.experiment-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.cache-controls { display: flex; align-items: center; margin-bottom: 30px; flex-wrap: wrap; gap: 10px; }
.cache-visualization { display: grid; grid-template-columns: 1fr 2fr; gap: 24px; margin-bottom: 30px; }
.cache-container { background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; padding: 20px; }
.cache-container h4 { font-size: 16px; color: #1e293b; margin-bottom: 15px; }
.cache-slots { display: flex; flex-direction: column; gap: 10px; }
.cache-slot { display: flex; align-items: center; padding: 15px; background: white; border-radius: 8px; border: 2px solid #e2e8f0; transition: all 0.3s; }
.cache-slot.occupied { border-color: #22c55e; }
.cache-slot.hit { background: #dcfce7; border-color: #22c55e; animation: pulse 0.5s; }
.cache-slot.miss { background: #fee2e2; border-color: #ef4444; }
.cache-slot.new-entry { animation: slideIn 0.5s; }
@keyframes pulse { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.05); } }
@keyframes slideIn { from { transform: translateX(-20px); opacity: 0; } to { transform: translateX(0); opacity: 1; } }
.slot-index { width: 30px; height: 30px; background: #e2e8f0; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 12px; color: #64748b; margin-right: 15px; }
.slot-data { flex: 1; }
.data-value { font-size: 20px; font-weight: bold; color: #1e293b; }
.data-info { font-size: 11px; color: #64748b; }
.slot-empty { flex: 1; color: #94a3b8; font-style: italic; }
.access-visualization { background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; padding: 20px; }
.access-visualization h4 { font-size: 16px; color: #1e293b; margin-bottom: 15px; }
.sequence-display { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; }
.sequence-item { width: 40px; height: 40px; background: white; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-weight: bold; border: 2px solid #e2e8f0; transition: all 0.3s; }
.sequence-item.current { border-color: #f59e0b; background: #fef3c7; transform: scale(1.2); }
.sequence-item.processed { background: #dcfce7; border-color: #22c55e; color: #22c55e; }
.sequence-item.future { opacity: 0.5; }
.current-access { padding: 15px; background: white; border-radius: 8px; text-align: center; }
.access-label { color: #64748b; margin-right: 10px; }
.access-value { font-size: 24px; font-weight: bold; color: #1e293b; }
.cache-statistics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin-bottom: 30px; }
.stat-box { background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); padding: 20px; border-radius: 12px; text-align: center; }
.stat-label { font-size: 12px; color: #64748b; margin-bottom: 8px; }
.stat-value { font-size: 28px; font-weight: bold; color: #1e293b; }
.stat-value.hit { color: #22c55e; }
.stat-value.miss { color: #ef4444; }
.simulation-log { background: #f8fafc; border-radius: 12px; padding: 20px; }
.simulation-log h4 { font-size: 16px; color: #1e293b; margin-bottom: 15px; }
.log-container { max-height: 200px; overflow-y: auto; }
.log-item { padding: 8px 0; font-size: 13px; border-bottom: 1px solid #e2e8f0; }
.log-item.hit { color: #22c55e; }
.log-item.miss { color: #ef4444; }
@media (max-width: 1200px) {
  .knowledge-content, .cache-visualization { grid-template-columns: 1fr; }
  .cache-statistics { grid-template-columns: repeat(2, 1fr); }
}
</style>
