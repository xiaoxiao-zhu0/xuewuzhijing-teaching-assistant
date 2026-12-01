<!-- 本实验页面由AI辅助生成 -->
<template>
  <div class="experiment-fullpage">
    <div class="back-nav">
      <el-button text @click="$emit('back')">
        <el-icon><ArrowLeft /></el-icon> 返回实验列表
      </el-button>
    </div>

    <div class="knowledge-section">
      <h2><el-icon :size="28" class="section-icon"><Reading /></el-icon>排序算法基础知识</h2>
      <div class="knowledge-content">
        <div class="knowledge-text">
          <h3>什么是排序算法？</h3>
          <p>排序算法是将一组数据按照特定顺序（通常是升序或降序）重新排列的算法。排序是计算机科学中最基础、最重要的操作之一。</p>
          <h3>冒泡排序原理</h3>
          <p>冒泡排序是一种简单的排序算法。它重复地走访过要排序的数列，一次比较两个元素，如果它们的顺序错误就把它们交换过来。</p>
          <h3>算法步骤</h3>
          <ol>
            <li>比较相邻的元素。如果第一个比第二个大，就交换它们两个</li>
            <li>对每一对相邻元素作同样的工作，从开始第一对到结尾的最后一对</li>
            <li>针对所有的元素重复以上的步骤，除了最后一个</li>
            <li>持续每次对越来越少的元素重复上面的步骤</li>
          </ol>
        </div>
        <div class="knowledge-visual">
          <h4>算法流程图</h4>
          <div class="flow-chart">
            <div class="flow-step">开始</div>
            <div class="flow-arrow">↓</div>
            <div class="flow-step">比较相邻元素</div>
            <div class="flow-arrow">↓</div>
            <div class="flow-step">是否需要交换?</div>
            <div class="flow-arrow">↓</div>
            <div class="flow-step">交换位置</div>
            <div class="flow-arrow">↓</div>
            <div class="flow-step">结束</div>
          </div>
        </div>
      </div>
    </div>

    <div class="experiment-section">
      <h2><el-icon :size="28" class="section-icon"><Mouse /></el-icon>实验操作区</h2>
      
      <div class="mode-selection">
        <el-radio-group v-model="experimentMode" size="large">
          <el-radio-button value="demo">
            <el-icon><VideoPlay /></el-icon> 自动演示
          </el-radio-button>
          <el-radio-button value="practice">
            <el-icon><EditPen /></el-icon> 动手实践
          </el-radio-button>
        </el-radio-group>
      </div>

      <div v-if="experimentMode === 'demo'" class="demo-mode">
        <div class="panel-header">
          <h3>排序算法自动演示</h3>
          <div class="controls">
            <el-select v-model="selectedAlgorithm" placeholder="选择算法" style="width: 150px; margin-right: 10px;">
              <el-option label="冒泡排序" value="bubble" />
              <el-option label="选择排序" value="selection" />
              <el-option label="插入排序" value="insertion" />
            </el-select>
            <el-select v-model="currentSpeed" placeholder="动画速度" style="width: 120px; margin-right: 10px;">
              <el-option label="慢速" value="slow" />
              <el-option label="正常" value="normal" />
              <el-option label="快速" value="fast" />
            </el-select>
            <el-button type="primary" @click="startSorting" :disabled="isSorting">开始排序</el-button>
            <el-button @click="resetArray" :disabled="isSorting">重置数组</el-button>
          </div>
        </div>
        <div class="sorting-visualization">
          <div class="sorting-canvas">
            <div 
              v-for="(item, index) in sortingArray" 
              :key="index"
              class="sorting-bar"
              :style="{ height: item.value * 3 + 'px', backgroundColor: getBarColor(item.status) }"
            >
              <span class="bar-value">{{ item.value }}</span>
            </div>
          </div>
          <div class="sorting-info">
            <h4>当前状态</h4>
            <p>{{ algorithmDescription }}</p>
            <div class="sorting-stats">
              <div class="stat-item">
                <span class="stat-label">比较次数:</span>
                <span class="stat-value">{{ compareCount }}</span>
              </div>
              <div class="stat-item">
                <span class="stat-label">交换次数:</span>
                <span class="stat-value">{{ swapCount }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="experimentMode === 'practice'" class="practice-mode">
        <div class="practice-header">
          <h3>动手实践 - 冒泡排序</h3>
          <div class="practice-controls">
            <el-button @click="initPractice">重新开始</el-button>
            <el-button @click="resetArray">重置数组</el-button>
          </div>
        </div>
        <div class="practice-instruction">
          <el-alert :title="practiceInstruction" :type="practiceStep === 'compare' ? 'warning' : 'info'" :closable="false" show-icon />
        </div>
        <div class="sorting-visualization">
          <div class="sorting-canvas">
            <div 
              v-for="(item, index) in sortingArray" 
              :key="index"
              class="sorting-bar practice-bar"
              :style="{ height: item.value * 3 + 'px', backgroundColor: getPracticeBarColor(item, index) }"
              :class="{ selected: selectedIndices.includes(index), 'can-select': canSelectIndex(index) }"
              @click="handleBarClick(index)"
            >
              <span class="bar-value">{{ item.value }}</span>
              <span v-if="isComparingIndex(index)" class="index-label">{{ getIndexLabel(index) }}</span>
            </div>
          </div>
          <div class="practice-info">
            <h4>操作指南</h4>
            <div class="step-indicator">
              <div class="step" :class="{ active: practiceStep === 'compare' }">1. 选择要比较的两个相邻元素</div>
              <div class="step" :class="{ active: practiceStep === 'decide' }">2. 判断是否需要交换</div>
              <div class="step" :class="{ active: practiceStep === 'swap' }">3. 执行交换操作</div>
            </div>
            <div class="practice-actions" v-if="practiceStep === 'decide'">
              <p>左边元素({{ sortingArray[selectedIndices[0]]?.value }}) > 右边元素({{ sortingArray[selectedIndices[1]]?.value }})?</p>
              <el-button type="primary" @click="decideSwap(true)">需要交换</el-button>
              <el-button @click="decideSwap(false)">不需要交换</el-button>
            </div>
            <div class="practice-actions" v-if="practiceStep === 'swap'">
              <p>点击"执行交换"按钮完成交换</p>
              <el-button type="success" @click="executeSwap">执行交换</el-button>
              <el-button @click="cancelSwap">取消</el-button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <el-dialog v-model="errorDialogVisible" title="提示" width="400px" :show-close="false" :close-on-click-modal="false">
      <div class="error-content">
        <el-icon :size="48" class="error-icon"><WarningFilled /></el-icon>
        <p class="error-message">你好像对流程还不是很清楚呢，要不要再仔细学习一下？</p>
      </div>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="scrollToKnowledge">返回学习概念</el-button>
          <el-button type="primary" @click="switchToDemo">查看自动演示</el-button>
          <el-button type="danger" @click="closeErrorDialog">关闭</el-button>
        </div>
      </template>
    </el-dialog>

    <el-dialog v-model="successDialogVisible" title="恭喜完成！" width="400px">
      <div class="success-content">
        <el-icon :size="48" class="success-icon"><CircleCheckFilled /></el-icon>
        <p class="success-message">太棒了！你已经成功完成了排序算法的实践！</p>
      </div>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="$emit('back')">返回实验列表</el-button>
          <el-button type="primary" @click="initPractice">再练习一次</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ArrowLeft, Reading, Mouse, VideoPlay, EditPen, WarningFilled, CircleCheckFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const emit = defineEmits(['back', 'complete'])

const experimentMode = ref('demo')
const selectedAlgorithm = ref('bubble')
const sortingArray = ref([])
const isSorting = ref(false)
const compareCount = ref(0)
const swapCount = ref(0)
const currentSpeed = ref('normal')

const ANIMATION_SPEED = { slow: 800, normal: 500, fast: 200 }

const algorithmDescription = computed(() => {
  const descriptions = {
    bubble: '冒泡排序：重复遍历数组，比较相邻元素，如果顺序错误就交换。时间复杂度 O(n²)',
    selection: '选择排序：每次从未排序部分选择最小元素。时间复杂度 O(n²)',
    insertion: '插入排序：将未排序元素逐个插入到已排序序列。时间复杂度 O(n²)'
  }
  return descriptions[selectedAlgorithm.value]
})

const generateArray = () => {
  sortingArray.value = Array.from({ length: 8 }, () => ({
    value: Math.floor(Math.random() * 50) + 10,
    status: 'normal'
  }))
  compareCount.value = 0
  swapCount.value = 0
}

const resetArray = () => {
  generateArray()
  initPractice()
}

const getBarColor = (status) => {
  const colors = { normal: '#409eff', comparing: '#e6a23c', swapping: '#f56c6c', sorted: '#67c23a' }
  return colors[status] || colors.normal
}

const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms))

const startSorting = async () => {
  isSorting.value = true
  compareCount.value = 0
  swapCount.value = 0
  
  if (selectedAlgorithm.value === 'bubble') await bubbleSort()
  else if (selectedAlgorithm.value === 'selection') await selectionSort()
  else if (selectedAlgorithm.value === 'insertion') await insertionSort()
  
  sortingArray.value.forEach(item => item.status = 'sorted')
  isSorting.value = false
  emit('complete')
}

const bubbleSort = async () => {
  const arr = sortingArray.value
  const n = arr.length
  const speed = ANIMATION_SPEED[currentSpeed.value]
  
  for (let i = 0; i < n - 1; i++) {
    for (let j = 0; j < n - i - 1; j++) {
      arr[j].status = 'comparing'
      arr[j + 1].status = 'comparing'
      compareCount.value++
      await sleep(speed)
      
      if (arr[j].value > arr[j + 1].value) {
        arr[j].status = 'swapping'
        arr[j + 1].status = 'swapping'
        swapCount.value++
        await sleep(speed)
        const temp = arr[j].value
        arr[j].value = arr[j + 1].value
        arr[j + 1].value = temp
      }
      arr[j].status = 'normal'
      arr[j + 1].status = 'normal'
    }
    arr[n - i - 1].status = 'sorted'
  }
  arr[0].status = 'sorted'
}

const selectionSort = async () => {
  const arr = sortingArray.value
  const n = arr.length
  const speed = ANIMATION_SPEED[currentSpeed.value]
  
  for (let i = 0; i < n - 1; i++) {
    let minIdx = i
    arr[i].status = 'comparing'
    for (let j = i + 1; j < n; j++) {
      arr[j].status = 'comparing'
      compareCount.value++
      await sleep(speed * 0.8)
      if (arr[j].value < arr[minIdx].value) {
        if (minIdx !== i) arr[minIdx].status = 'normal'
        minIdx = j
        arr[minIdx].status = 'swapping'
      } else {
        arr[j].status = 'normal'
      }
    }
    if (minIdx !== i) {
      swapCount.value++
      const temp = arr[i].value
      arr[i].value = arr[minIdx].value
      arr[minIdx].value = temp
    }
    arr[i].status = 'sorted'
    arr[minIdx].status = 'normal'
  }
  arr[n - 1].status = 'sorted'
}

const insertionSort = async () => {
  const arr = sortingArray.value
  const n = arr.length
  const speed = ANIMATION_SPEED[currentSpeed.value]
  
  for (let i = 1; i < n; i++) {
    const key = arr[i].value
    let j = i - 1
    arr[i].status = 'comparing'
    await sleep(speed)
    while (j >= 0 && arr[j].value > key) {
      arr[j].status = 'comparing'
      arr[j + 1].status = 'swapping'
      compareCount.value++
      swapCount.value++
      await sleep(speed)
      arr[j + 1].value = arr[j].value
      arr[j].status = 'sorted'
      j--
    }
    arr[j + 1].value = key
    for (let k = 0; k <= i; k++) arr[k].status = 'sorted'
    await sleep(speed)
  }
  for (let i = 0; i < n; i++) arr[i].status = 'sorted'
}

// 实践模式
const practiceStep = ref('compare')
const selectedIndices = ref([])
const comparingPair = ref({ i: 0, j: 1 })
const currentRound = ref(1)
const userActionCount = ref(0)
const errorDialogVisible = ref(false)
const successDialogVisible = ref(false)

const practiceInstruction = computed(() => {
  const instructions = {
    compare: '请选中两个相邻的元素进行比较（点击第一个元素，再点击它右边的元素）',
    decide: '判断这两个元素是否需要交换位置',
    swap: '请执行交换操作'
  }
  return instructions[practiceStep.value]
})

const initPractice = () => {
  generateArray()
  practiceStep.value = 'compare'
  selectedIndices.value = []
  comparingPair.value = { i: 0, j: 1 }
  currentRound.value = 1
  userActionCount.value = 0
  errorDialogVisible.value = false
  successDialogVisible.value = false
}

const canSelectIndex = (index) => {
  if (practiceStep.value !== 'compare') return false
  if (selectedIndices.value.length === 0) return index < sortingArray.value.length - currentRound.value
  if (selectedIndices.value.length === 1) return index === selectedIndices.value[0] + 1
  return false
}

const isComparingIndex = (index) => selectedIndices.value.includes(index)
const getIndexLabel = (index) => selectedIndices.value.length === 2 ? (index === selectedIndices.value[0] ? '左' : '右') : ''

const getPracticeBarColor = (item, index) => {
  if (index >= sortingArray.value.length - currentRound.value + 1) return '#67c23a'
  if (selectedIndices.value.includes(index)) return practiceStep.value === 'swap' ? '#f56c6c' : '#e6a23c'
  return '#409eff'
}

const handleBarClick = (index) => {
  if (practiceStep.value !== 'compare') return
  if (!canSelectIndex(index)) {
    ElMessage.warning('请按照正确的顺序选择相邻的元素！')
    return
  }
  if (selectedIndices.value.length === 0 && index !== comparingPair.value.i) {
    showError()
    return
  }
  if (selectedIndices.value.length === 1 && index !== comparingPair.value.j) {
    showError()
    return
  }
  selectedIndices.value.push(index)
  if (selectedIndices.value.length === 2) {
    practiceStep.value = 'decide'
    userActionCount.value++
  }
}

const decideSwap = (needSwap) => {
  const i = selectedIndices.value[0]
  const j = selectedIndices.value[1]
  const shouldSwap = sortingArray.value[i].value > sortingArray.value[j].value
  if (needSwap === shouldSwap) {
    if (needSwap) practiceStep.value = 'swap'
    else moveToNextPair()
  } else {
    showError()
  }
}

const executeSwap = () => {
  const i = selectedIndices.value[0]
  const j = selectedIndices.value[1]
  const temp = sortingArray.value[i].value
  sortingArray.value[i].value = sortingArray.value[j].value
  sortingArray.value[j].value = temp
  moveToNextPair()
}

const cancelSwap = () => { practiceStep.value = 'decide' }

const moveToNextPair = () => {
  const n = sortingArray.value.length
  if (comparingPair.value.j >= n - currentRound.value) {
    currentRound.value++
    comparingPair.value = { i: 0, j: 1 }
    if (currentRound.value >= n) {
      successDialogVisible.value = true
      emit('complete')
      return
    }
  } else {
    comparingPair.value.i++
    comparingPair.value.j++
  }
  selectedIndices.value = []
  practiceStep.value = 'compare'
}

const showError = () => { errorDialogVisible.value = true }
const closeErrorDialog = () => { errorDialogVisible.value = false }
const scrollToKnowledge = () => {
  errorDialogVisible.value = false
  experimentMode.value = 'demo'
  setTimeout(() => {
    const knowledgeSection = document.querySelector('.knowledge-section')
    if (knowledgeSection) knowledgeSection.scrollIntoView({ behavior: 'smooth' })
  }, 100)
}
const switchToDemo = () => {
  errorDialogVisible.value = false
  experimentMode.value = 'demo'
}

onMounted(() => { generateArray() })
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
.knowledge-text ol { padding-left: 20px; color: #64748b; line-height: 2; }
.knowledge-visual { background: #f8fafc; border-radius: 12px; padding: 20px; }
.knowledge-visual h4 { font-size: 14px; color: #1e293b; margin-bottom: 15px; text-align: center; }
.flow-chart { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.flow-step { background: linear-gradient(135deg, #22c55e 0%, #16a34a 100%); color: white; padding: 10px 20px; border-radius: 8px; font-size: 13px; text-align: center; min-width: 120px; }
.flow-arrow { color: #22c55e; font-size: 16px; font-weight: bold; }
.experiment-section { background: white; border-radius: 16px; padding: 30px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.experiment-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.mode-selection { display: flex; justify-content: center; margin-bottom: 30px; }
.panel-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; padding-bottom: 16px; border-bottom: 1px solid #e5e7eb; }
.panel-header h3 { font-size: 18px; color: #1e293b; }
.controls { display: flex; align-items: center; }
.sorting-visualization { display: grid; grid-template-columns: 2fr 1fr; gap: 24px; }
.sorting-canvas { height: 350px; background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; border: 2px solid #e2e8f0; display: flex; align-items: flex-end; justify-content: center; padding: 20px; gap: 8px; }
.sorting-bar { width: 50px; min-height: 20px; border-radius: 4px 4px 0 0; display: flex; flex-direction: column; align-items: center; justify-content: flex-start; transition: all 0.3s ease; position: relative; padding-top: 8px; }
.sorting-bar.practice-bar { cursor: pointer; }
.sorting-bar.practice-bar.can-select:hover { transform: scale(1.05); box-shadow: 0 0 15px rgba(34, 197, 94, 0.5); }
.sorting-bar.selected { box-shadow: 0 0 20px rgba(230, 162, 60, 0.6); transform: scale(1.1); }
.bar-value { font-size: 14px; color: white; font-weight: 600; }
.index-label { font-size: 12px; color: white; margin-top: 4px; background: rgba(0,0,0,0.3); padding: 2px 6px; border-radius: 4px; }
.sorting-info { padding: 20px; background: #f8fafc; border-radius: 12px; }
.sorting-info h4 { font-size: 14px; color: #1e293b; margin-bottom: 12px; }
.sorting-info p { font-size: 12px; color: #64748b; line-height: 1.6; margin-bottom: 16px; }
.sorting-stats { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 20px; }
.stat-item { background: white; padding: 12px; border-radius: 8px; text-align: center; }
.stat-label { display: block; font-size: 11px; color: #64748b; margin-bottom: 4px; }
.stat-value { font-size: 20px; font-weight: 600; color: #1e293b; }
.practice-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; padding-bottom: 16px; border-bottom: 1px solid #e5e7eb; }
.practice-header h3 { font-size: 18px; color: #1e293b; }
.practice-instruction { margin-bottom: 20px; }
.practice-info { padding: 20px; background: #f8fafc; border-radius: 12px; }
.practice-info h4 { font-size: 14px; color: #1e293b; margin-bottom: 15px; }
.step-indicator { display: flex; flex-direction: column; gap: 10px; margin-bottom: 20px; }
.step { padding: 12px 16px; background: white; border-radius: 8px; font-size: 13px; color: #64748b; border-left: 3px solid #e2e8f0; transition: all 0.3s ease; }
.step.active { border-left-color: #22c55e; background: #f0fdf4; color: #16a34a; font-weight: 500; }
.practice-actions { background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; text-align: center; }
.practice-actions p { margin-bottom: 15px; color: #64748b; }
.error-content, .success-content { text-align: center; padding: 20px; }
.error-icon { color: #f56c6c; margin-bottom: 15px; }
.success-icon { color: #67c23a; margin-bottom: 15px; }
.error-message, .success-message { font-size: 16px; color: #1e293b; line-height: 1.6; }
.dialog-footer { display: flex; justify-content: center; gap: 10px; }
@media (max-width: 1200px) {
  .knowledge-content, .sorting-visualization { grid-template-columns: 1fr; }
}
</style>
