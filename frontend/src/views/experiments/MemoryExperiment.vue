<!-- 本实验页面由AI辅助生成 -->
<template>
  <div class="experiment-fullpage">
    <div class="back-nav">
      <el-button text @click="$emit('back')">
        <el-icon><ArrowLeft /></el-icon> 返回实验列表
      </el-button>
    </div>

    <div class="knowledge-section">
      <h2><el-icon :size="28" class="section-icon"><Grid /></el-icon>内存管理基础</h2>
      <div class="knowledge-content">
        <div class="knowledge-text">
          <h3>什么是内存管理？</h3>
          <p>内存管理是操作系统的重要功能，负责分配和回收内存空间，确保多个程序能高效、安全地共享内存资源。</p>
          <h3>内存分配算法</h3>
          <ul>
            <li><strong>首次适应（First Fit）</strong>：从内存起始位置查找，选择第一个足够大的空闲分区</li>
            <li><strong>最佳适应（Best Fit）</strong>：选择能满足要求的最小空闲分区，减少碎片</li>
            <li><strong>最坏适应（Worst Fit）</strong>：选择最大的空闲分区，保留大块空间</li>
          </ul>
          <h3>内存碎片</h3>
          <p>内部碎片：分配给进程的内存大于其实际需要<br>外部碎片：分散的小块空闲内存无法被有效利用</p>
        </div>
        <div class="knowledge-visual">
          <h4>内存分区示意</h4>
          <div class="memory-demo">
            <div class="memory-block occupied">已分配</div>
            <div class="memory-block free">空闲</div>
            <div class="memory-block occupied">已分配</div>
            <div class="memory-block free">空闲</div>
            <div class="memory-block occupied">已分配</div>
          </div>
        </div>
      </div>
    </div>

    <div class="experiment-section">
      <h2><el-icon :size="28" class="section-icon"><Mouse /></el-icon>内存分配模拟</h2>
      
      <div class="memory-controls">
        <el-select v-model="allocationAlgorithm" placeholder="选择分配算法" style="width: 180px;">
          <el-option label="首次适应 (First Fit)" value="first" />
          <el-option label="最佳适应 (Best Fit)" value="best" />
          <el-option label="最坏适应 (Worst Fit)" value="worst" />
        </el-select>
        <el-input-number v-model="processSize" :min="10" :max="200" :step="10" placeholder="进程大小" style="margin-left: 10px;" />
        <el-button type="primary" @click="allocateMemory" style="margin-left: 10px;">分配内存</el-button>
        <el-button @click="compactMemory">内存紧缩</el-button>
        <el-button @click="resetMemory">重置</el-button>
      </div>

      <div class="memory-visualization">
        <div class="memory-container">
          <h4>内存空间 (总容量: 1024KB)</h4>
          <div class="memory-bar">
            <div 
              v-for="(block, index) in memoryBlocks" 
              :key="index"
              class="memory-segment"
              :class="{ occupied: block.occupied, free: !block.occupied, selected: selectedBlock === index }"
              :style="{ height: (block.size / 1024 * 100) + '%' }"
              @click="selectBlock(index)"
            >
              <div class="segment-info">
                <span class="segment-size">{{ block.size }}KB</span>
                <span v-if="block.processId" class="segment-process">{{ block.processId }}</span>
              </div>
            </div>
          </div>
          <div class="memory-scale">
            <span>0KB</span>
            <span>512KB</span>
            <span>1024KB</span>
          </div>
        </div>

        <div class="memory-stats">
          <h4>内存统计</h4>
          <div class="stat-row">
            <span class="stat-label">已使用:</span>
            <span class="stat-value">{{ usedMemory }}KB ({{ usedPercentage }}%)</span>
          </div>
          <div class="stat-row">
            <span class="stat-label">空闲:</span>
            <span class="stat-value">{{ freeMemorySize }}KB ({{ freePercentage }}%)</span>
          </div>
          <div class="stat-row">
            <span class="stat-label">碎片数:</span>
            <span class="stat-value">{{ fragmentCount }}</span>
          </div>
          <div class="process-list" v-if="allocatedProcesses.length > 0">
            <h5>已分配进程</h5>
            <div v-for="proc in allocatedProcesses" :key="proc.id" class="process-item">
              <span>{{ proc.id }}: {{ proc.size }}KB</span>
              <el-button type="danger" size="small" @click="releaseMemory(proc.id)">释放</el-button>
            </div>
          </div>
        </div>
      </div>

      <div class="allocation-log">
        <h4>分配记录</h4>
        <div class="log-container">
          <div v-for="(log, idx) in allocationLogs" :key="idx" class="log-item" :class="log.type">
            {{ log.message }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ArrowLeft, Grid, Mouse } from '@element-plus/icons-vue'

const emit = defineEmits(['back', 'complete'])

const allocationAlgorithm = ref('first')
const processSize = ref(50)
const memoryBlocks = ref([
  { size: 200, occupied: false, processId: null },
  { size: 150, occupied: true, processId: 'P1' },
  { size: 300, occupied: false, processId: null },
  { size: 100, occupied: true, processId: 'P2' },
  { size: 274, occupied: false, processId: null }
])
const allocatedProcesses = ref([
  { id: 'P1', size: 150 },
  { id: 'P2', size: 100 }
])
const allocationLogs = ref([])
const selectedBlock = ref(null)
let processCounter = 3

const usedMemory = computed(() => {
  return memoryBlocks.value.filter(b => b.occupied).reduce((sum, b) => sum + b.size, 0)
})

const freeMemorySize = computed(() => {
  return memoryBlocks.value.filter(b => !b.occupied).reduce((sum, b) => sum + b.size, 0)
})

const usedPercentage = computed(() => {
  return ((usedMemory.value / 1024) * 100).toFixed(1)
})

const freePercentage = computed(() => {
  return ((freeMemorySize.value / 1024) * 100).toFixed(1)
})

const fragmentCount = computed(() => {
  return memoryBlocks.value.filter(b => !b.occupied && b.size < 50).length
})

const selectBlock = (index) => {
  selectedBlock.value = selectedBlock.value === index ? null : index
}

const allocateMemory = () => {
  const size = processSize.value
  if (size <= 0 || size > 1024) {
    allocationLogs.value.unshift({ type: 'error', message: `无效的大小: ${size}KB` })
    return
  }

  let allocatedIndex = -1

  if (allocationAlgorithm.value === 'first') {
    // 首次适应
    allocatedIndex = memoryBlocks.value.findIndex(b => !b.occupied && b.size >= size)
  } else if (allocationAlgorithm.value === 'best') {
    // 最佳适应
    let bestFit = -1
    let minSize = Infinity
    memoryBlocks.value.forEach((b, idx) => {
      if (!b.occupied && b.size >= size && b.size < minSize) {
        minSize = b.size
        bestFit = idx
      }
    })
    allocatedIndex = bestFit
  } else if (allocationAlgorithm.value === 'worst') {
    // 最坏适应
    let worstFit = -1
    let maxSize = -1
    memoryBlocks.value.forEach((b, idx) => {
      if (!b.occupied && b.size >= size && b.size > maxSize) {
        maxSize = b.size
        worstFit = idx
      }
    })
    allocatedIndex = worstFit
  }

  if (allocatedIndex === -1) {
    allocationLogs.value.unshift({ type: 'error', message: `内存不足，无法分配 ${size}KB` })
    return
  }

  const block = memoryBlocks.value[allocatedIndex]
  const processId = `P${processCounter++}`

  if (block.size > size + 10) {
    // 分割块
    const remainingSize = block.size - size
    block.size = size
    block.occupied = true
    block.processId = processId
    
    // 插入剩余空间
    memoryBlocks.value.splice(allocatedIndex + 1, 0, {
      size: remainingSize,
      occupied: false,
      processId: null
    })
  } else {
    block.occupied = true
    block.processId = processId
  }

  allocatedProcesses.value.push({ id: processId, size })
  allocationLogs.value.unshift({ type: 'success', message: `成功分配 ${size}KB 给 ${processId}` })
  emit('complete')
}

const releaseMemory = (processId) => {
  const blockIndex = memoryBlocks.value.findIndex(b => b.processId === processId)
  if (blockIndex === -1) return

  const block = memoryBlocks.value[blockIndex]
  block.occupied = false
  block.processId = null

  // 合并相邻的空闲块
  mergeFreeBlocks()

  allocatedProcesses.value = allocatedProcesses.value.filter(p => p.id !== processId)
  allocationLogs.value.unshift({ type: 'info', message: `释放 ${processId} 的内存` })
}

const mergeFreeBlocks = () => {
  for (let i = 0; i < memoryBlocks.value.length - 1; i++) {
    if (!memoryBlocks.value[i].occupied && !memoryBlocks.value[i + 1].occupied) {
      memoryBlocks.value[i].size += memoryBlocks.value[i + 1].size
      memoryBlocks.value.splice(i + 1, 1)
      i--
    }
  }
}

const compactMemory = () => {
  const totalUsed = usedMemory.value
  const totalFree = freeMemory.value

  memoryBlocks.value = [
    { size: totalUsed, occupied: true, processId: '合并' },
    { size: totalFree, occupied: false, processId: null }
  ]

  allocationLogs.value.unshift({ type: 'info', message: '内存紧缩完成，碎片已合并' })
}

const resetMemory = () => {
  memoryBlocks.value = [
    { size: 200, occupied: false, processId: null },
    { size: 150, occupied: true, processId: 'P1' },
    { size: 300, occupied: false, processId: null },
    { size: 100, occupied: true, processId: 'P2' },
    { size: 274, occupied: false, processId: null }
  ]
  allocatedProcesses.value = [
    { id: 'P1', size: 150 },
    { id: 'P2', size: 100 }
  ]
  allocationLogs.value = []
  processCounter = 3
}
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
.memory-demo { display: flex; flex-direction: column; gap: 5px; }
.memory-block { padding: 15px; border-radius: 8px; text-align: center; color: white; font-size: 12px; }
.memory-block.occupied { background: #22c55e; }
.memory-block.free { background: #e2e8f0; color: #64748b; border: 2px dashed #94a3b8; }
.experiment-section { background: white; border-radius: 16px; padding: 30px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.experiment-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.memory-controls { display: flex; align-items: center; margin-bottom: 30px; flex-wrap: wrap; gap: 10px; }
.memory-visualization { display: grid; grid-template-columns: 2fr 1fr; gap: 24px; }
.memory-container { background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; padding: 20px; }
.memory-container h4 { font-size: 16px; color: #1e293b; margin-bottom: 15px; }
.memory-bar { height: 400px; border: 2px solid #e2e8f0; border-radius: 8px; display: flex; flex-direction: column; overflow: hidden; }
.memory-segment { width: 100%; display: flex; align-items: center; justify-content: center; cursor: pointer; transition: all 0.3s; position: relative; border-bottom: 1px solid rgba(255,255,255,0.3); }
.memory-segment:last-child { border-bottom: none; }
.memory-segment.occupied { background: linear-gradient(135deg, #22c55e 0%, #16a34a 100%); }
.memory-segment.free { background: #e2e8f0; border: 2px dashed #94a3b8; }
.memory-segment.selected { box-shadow: inset 0 0 0 3px #f59e0b; }
.segment-info { text-align: center; color: white; }
.memory-segment.free .segment-info { color: #64748b; }
.segment-size { display: block; font-size: 12px; font-weight: bold; }
.segment-process { display: block; font-size: 10px; margin-top: 2px; }
.memory-scale { display: flex; justify-content: space-between; margin-top: 10px; font-size: 12px; color: #64748b; }
.memory-stats { background: #f8fafc; border-radius: 12px; padding: 20px; }
.memory-stats h4 { font-size: 16px; color: #1e293b; margin-bottom: 15px; }
.stat-row { display: flex; justify-content: space-between; margin-bottom: 10px; font-size: 14px; }
.stat-label { color: #64748b; }
.stat-value { color: #1e293b; font-weight: bold; }
.process-list { margin-top: 20px; padding-top: 20px; border-top: 1px solid #e2e8f0; }
.process-list h5 { font-size: 14px; color: #1e293b; margin-bottom: 10px; }
.process-item { display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid #e2e8f0; font-size: 13px; }
.allocation-log { margin-top: 30px; background: #f8fafc; border-radius: 12px; padding: 20px; }
.allocation-log h4 { font-size: 16px; color: #1e293b; margin-bottom: 15px; }
.log-container { max-height: 150px; overflow-y: auto; }
.log-item { padding: 8px 0; font-size: 13px; border-bottom: 1px solid #e2e8f0; }
.log-item.success { color: #22c55e; }
.log-item.error { color: #ef4444; }
.log-item.info { color: #3b82f6; }
@media (max-width: 1200px) {
  .knowledge-content, .memory-visualization { grid-template-columns: 1fr; }
}
</style>
