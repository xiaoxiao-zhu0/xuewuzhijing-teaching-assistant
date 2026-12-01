<!-- 本实验页面由AI辅助生成 -->
<template>
  <div class="experiment-fullpage">
    <div class="back-nav">
      <el-button text @click="$emit('back')">
        <el-icon><ArrowLeft /></el-icon> 返回实验列表
      </el-button>
    </div>

    <div class="knowledge-section">
      <h2><el-icon :size="28" class="section-icon"><Coin /></el-icon>数据结构基础</h2>
      <div class="knowledge-content">
        <div class="knowledge-text">
          <h3>什么是数据结构？</h3>
          <p>数据结构是计算机中存储、组织数据的方式，是算法设计的基础。常见的数据结构包括栈、队列、链表、树等。</p>
          <h3>栈（Stack）</h3>
          <p>后进先出（LIFO）的数据结构，只能在栈顶进行插入和删除操作。</p>
          <h3>队列（Queue）</h3>
          <p>先进先出（FIFO）的数据结构，在队尾插入，在队头删除。</p>
          <h3>二叉树（Binary Tree）</h3>
          <p>每个节点最多有两个子节点的树形结构，常用于搜索和排序。</p>
        </div>
        <div class="knowledge-visual">
          <h4>结构对比</h4>
          <div class="structure-compare">
            <div class="compare-item">
              <div class="stack-visual">
                <div class="stack-item">3</div>
                <div class="stack-item">2</div>
                <div class="stack-item">1</div>
              </div>
              <span>栈: LIFO</span>
            </div>
            <div class="compare-item">
              <div class="queue-visual">
                <div class="queue-item">1</div>
                <div class="queue-item">2</div>
                <div class="queue-item">3</div>
              </div>
              <span>队列: FIFO</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="experiment-section">
      <h2><el-icon :size="28" class="section-icon"><Mouse /></el-icon>数据结构操作</h2>
      
      <div class="structure-selector">
        <el-radio-group v-model="currentStructure" size="large">
          <el-radio-button value="stack">栈</el-radio-button>
          <el-radio-button value="queue">队列</el-radio-button>
          <el-radio-button value="tree">二叉树</el-radio-button>
        </el-radio-group>
      </div>

      <!-- 栈操作 -->
      <div v-if="currentStructure === 'stack'" class="structure-demo">
        <div class="operation-panel">
          <el-input v-model="inputValue" placeholder="输入值" style="width: 150px; margin-right: 10px;" />
          <el-button type="primary" @click="pushStack">压栈 (Push)</el-button>
          <el-button @click="popStack" :disabled="stack.length === 0">出栈 (Pop)</el-button>
          <el-button @click="clearStack">清空</el-button>
        </div>
        <div class="visualization-area">
          <div class="stack-container">
            <div class="stack-top-label" v-if="stack.length > 0">↑ 栈顶</div>
            <div class="stack-items">
              <div v-for="(item, index) in stack" :key="index" class="stack-item-anim" :class="{ 'new-item': index === 0 && justPushed }">
                {{ item }}
              </div>
            </div>
            <div class="stack-bottom-label">栈底</div>
          </div>
          <div class="operation-log">
            <h4>操作记录</h4>
            <div v-for="(log, idx) in operationLogs" :key="idx" class="log-item">{{ log }}</div>
          </div>
        </div>
      </div>

      <!-- 队列操作 -->
      <div v-if="currentStructure === 'queue'" class="structure-demo">
        <div class="operation-panel">
          <el-input v-model="inputValue" placeholder="输入值" style="width: 150px; margin-right: 10px;" />
          <el-button type="primary" @click="enqueue">入队 (Enqueue)</el-button>
          <el-button @click="dequeue" :disabled="queue.length === 0">出队 (Dequeue)</el-button>
          <el-button @click="clearQueue">清空</el-button>
        </div>
        <div class="visualization-area">
          <div class="queue-container">
            <div class="queue-label front">队头 ↑</div>
            <div class="queue-items">
              <div v-for="(item, index) in queue" :key="index" class="queue-item-anim" :class="{ 'new-item': index === queue.length - 1 && justEnqueued }">
                {{ item }}
              </div>
            </div>
            <div class="queue-label rear">↑ 队尾</div>
          </div>
          <div class="operation-log">
            <h4>操作记录</h4>
            <div v-for="(log, idx) in operationLogs" :key="idx" class="log-item">{{ log }}</div>
          </div>
        </div>
      </div>

      <!-- 二叉树操作 -->
      <div v-if="currentStructure === 'tree'" class="structure-demo">
        <div class="operation-panel">
          <el-input v-model="inputValue" placeholder="输入节点值" style="width: 150px; margin-right: 10px;" />
          <el-button type="primary" @click="insertNode">插入节点</el-button>
          <el-button @click="clearTree">清空树</el-button>
          <el-select v-model="traverseType" placeholder="遍历方式" style="width: 120px; margin-left: 10px;">
            <el-option label="前序遍历" value="preorder" />
            <el-option label="中序遍历" value="inorder" />
            <el-option label="后序遍历" value="postorder" />
          </el-select>
          <el-button @click="traverseTree" :disabled="!treeRoot">遍历</el-button>
        </div>
        <div class="tree-visualization">
          <div class="tree-canvas" ref="treeCanvas">
            <svg class="tree-svg" :viewBox="`0 0 ${treeWidth} ${treeHeight}`">
              <g v-for="(link, idx) in treeLinks" :key="'link-'+idx">
                <line :x1="link.x1" :y1="link.y1" :x2="link.x2" :y2="link.y2" stroke="#22c55e" stroke-width="2" />
              </g>
              <g v-for="(node, idx) in treeNodes" :key="'node-'+idx">
                <circle :cx="node.x" :cy="node.y" r="20" :fill="node.highlighted ? '#f59e0b' : '#22c55e'" stroke="#fff" stroke-width="2" />
                <text :x="node.x" :y="node.y" text-anchor="middle" dy="0.35em" fill="white" font-size="14">{{ node.value }}</text>
              </g>
            </svg>
          </div>
          <div class="traverse-result" v-if="traverseResult.length > 0">
            <h4>遍历结果</h4>
            <div class="result-items">
              <span v-for="(val, idx) in traverseResult" :key="idx" class="result-item">{{ val }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import { ArrowLeft, Coin, Mouse } from '@element-plus/icons-vue'

const emit = defineEmits(['back', 'complete'])

const currentStructure = ref('stack')
const inputValue = ref('')
const operationLogs = ref([])

// 栈
const stack = ref([])
const justPushed = ref(false)

const pushStack = () => {
  if (!inputValue.value) return
  stack.value.unshift(inputValue.value)
  operationLogs.value.unshift(`压栈: ${inputValue.value}`)
  justPushed.value = true
  setTimeout(() => justPushed.value = false, 500)
  inputValue.value = ''
  emit('complete')
}

const popStack = () => {
  if (stack.value.length === 0) return
  const val = stack.value.shift()
  operationLogs.value.unshift(`出栈: ${val}`)
}

const clearStack = () => {
  stack.value = []
  operationLogs.value.unshift('清空栈')
}

// 队列
const queue = ref([])
const justEnqueued = ref(false)

const enqueue = () => {
  if (!inputValue.value) return
  queue.value.push(inputValue.value)
  operationLogs.value.unshift(`入队: ${inputValue.value}`)
  justEnqueued.value = true
  setTimeout(() => justEnqueued.value = false, 500)
  inputValue.value = ''
  emit('complete')
}

const dequeue = () => {
  if (queue.value.length === 0) return
  const val = queue.value.shift()
  operationLogs.value.unshift(`出队: ${val}`)
}

const clearQueue = () => {
  queue.value = []
  operationLogs.value.unshift('清空队列')
}

// 二叉树
const treeRoot = ref(null)
const treeNodes = ref([])
const treeLinks = ref([])
const treeWidth = 800
const treeHeight = 300
const traverseType = ref('inorder')
const traverseResult = ref([])

class TreeNode {
  constructor(value) {
    this.value = value
    this.left = null
    this.right = null
    this.x = 0
    this.y = 0
    this.highlighted = false
  }
}

const insertNode = () => {
  if (!inputValue.value) return
  const val = parseInt(inputValue.value)
  if (isNaN(val)) return
  
  if (!treeRoot.value) {
    treeRoot.value = new TreeNode(val)
  } else {
    insertBST(treeRoot.value, val)
  }
  updateTreeVisualization()
  operationLogs.value.unshift(`插入节点: ${val}`)
  inputValue.value = ''
  emit('complete')
}

const insertBST = (node, val) => {
  if (val < node.value) {
    if (!node.left) node.left = new TreeNode(val)
    else insertBST(node.left, val)
  } else {
    if (!node.right) node.right = new TreeNode(val)
    else insertBST(node.right, val)
  }
}

const clearTree = () => {
  treeRoot.value = null
  treeNodes.value = []
  treeLinks.value = []
  traverseResult.value = []
  operationLogs.value.unshift('清空树')
}

const updateTreeVisualization = () => {
  treeNodes.value = []
  treeLinks.value = []
  if (!treeRoot.value) return
  
  const nodes = []
  const links = []
  
  const calculatePositions = (node, depth, index, totalAtDepth) => {
    if (!node) return
    
    const x = (index + 0.5) * (treeWidth / totalAtDepth)
    const y = depth * 60 + 40
    
    node.x = x
    node.y = y
    nodes.push(node)
    
    if (node.left) {
      links.push({ x1: x, y1: y, x2: 0, y2: 0 })
      calculatePositions(node.left, depth + 1, index * 2, totalAtDepth * 2)
      links[links.length - 1].x2 = node.left.x
      links[links.length - 1].y2 = node.left.y
    }
    
    if (node.right) {
      links.push({ x1: x, y1: y, x2: 0, y2: 0 })
      calculatePositions(node.right, depth + 1, index * 2 + 1, totalAtDepth * 2)
      links[links.length - 1].x2 = node.right.x
      links[links.length - 1].y2 = node.right.y
    }
  }
  
  calculatePositions(treeRoot.value, 0, 0, 1)
  treeNodes.value = nodes
  treeLinks.value = links
}

const traverseTree = async () => {
  traverseResult.value = []
  const result = []
  
  const highlightNode = async (node) => {
    node.highlighted = true
    updateTreeVisualization()
    await new Promise(r => setTimeout(r, 500))
    node.highlighted = false
    updateTreeVisualization()
  }
  
  const preorder = async (node) => {
    if (!node) return
    await highlightNode(node)
    result.push(node.value)
    await preorder(node.left)
    await preorder(node.right)
  }
  
  const inorder = async (node) => {
    if (!node) return
    await inorder(node.left)
    await highlightNode(node)
    result.push(node.value)
    await inorder(node.right)
  }
  
  const postorder = async (node) => {
    if (!node) return
    await postorder(node.left)
    await postorder(node.right)
    await highlightNode(node)
    result.push(node.value)
  }
  
  if (traverseType.value === 'preorder') await preorder(treeRoot.value)
  else if (traverseType.value === 'inorder') await inorder(treeRoot.value)
  else if (traverseType.value === 'postorder') await postorder(treeRoot.value)
  
  traverseResult.value = result
  operationLogs.value.unshift(`${traverseType.value === 'preorder' ? '前序' : traverseType.value === 'inorder' ? '中序' : '后序'}遍历完成`)
}

watch(currentStructure, () => {
  operationLogs.value = []
  traverseResult.value = []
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
.knowledge-visual { background: #f8fafc; border-radius: 12px; padding: 20px; }
.knowledge-visual h4 { font-size: 14px; color: #1e293b; margin-bottom: 15px; text-align: center; }
.structure-compare { display: flex; flex-direction: column; gap: 20px; }
.compare-item { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.stack-visual { display: flex; flex-direction: column; align-items: center; border: 2px solid #22c55e; border-radius: 8px; padding: 5px; min-width: 60px; }
.stack-item { width: 40px; height: 30px; background: #22c55e; color: white; display: flex; align-items: center; justify-content: center; margin: 2px 0; border-radius: 4px; }
.queue-visual { display: flex; border: 2px solid #22c55e; border-radius: 8px; padding: 5px; }
.queue-item { width: 40px; height: 40px; background: #22c55e; color: white; display: flex; align-items: center; justify-content: center; margin: 0 2px; border-radius: 4px; }
.experiment-section { background: white; border-radius: 16px; padding: 30px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.experiment-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.structure-selector { display: flex; justify-content: center; margin-bottom: 30px; }
.structure-demo { margin-top: 20px; }
.operation-panel { display: flex; align-items: center; margin-bottom: 20px; flex-wrap: wrap; gap: 10px; }
.visualization-area { display: grid; grid-template-columns: 2fr 1fr; gap: 24px; }
.stack-container, .queue-container { background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; padding: 30px; min-height: 300px; display: flex; flex-direction: column; align-items: center; }
.stack-top-label, .queue-label { color: #22c55e; font-weight: bold; margin-bottom: 10px; }
.stack-items, .queue-items { display: flex; flex-direction: column; align-items: center; flex: 1; }
.queue-items { flex-direction: row; }
.stack-item-anim, .queue-item-anim { width: 80px; height: 50px; background: #22c55e; color: white; display: flex; align-items: center; justify-content: center; margin: 5px 0; border-radius: 8px; font-size: 18px; font-weight: bold; transition: all 0.3s; }
.queue-item-anim { margin: 0 5px; }
.new-item { animation: popIn 0.5s ease; }
@keyframes popIn { 0% { transform: scale(0); } 50% { transform: scale(1.2); } 100% { transform: scale(1); } }
.stack-bottom-label { color: #64748b; margin-top: 10px; }
.operation-log { background: #f8fafc; border-radius: 12px; padding: 20px; max-height: 300px; overflow-y: auto; }
.operation-log h4 { font-size: 14px; color: #1e293b; margin-bottom: 12px; }
.log-item { font-size: 12px; color: #64748b; padding: 5px 0; border-bottom: 1px solid #e2e8f0; }
.tree-visualization { display: grid; grid-template-columns: 2fr 1fr; gap: 24px; }
.tree-canvas { background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; height: 300px; }
.tree-svg { width: 100%; height: 100%; }
.traverse-result { background: #f8fafc; border-radius: 12px; padding: 20px; }
.traverse-result h4 { font-size: 14px; color: #1e293b; margin-bottom: 12px; }
.result-items { display: flex; flex-wrap: wrap; gap: 8px; }
.result-item { background: #22c55e; color: white; padding: 5px 12px; border-radius: 4px; font-size: 14px; }
@media (max-width: 1200px) {
  .knowledge-content, .visualization-area, .tree-visualization { grid-template-columns: 1fr; }
}
</style>
