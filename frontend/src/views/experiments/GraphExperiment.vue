<!-- 本实验页面由AI辅助生成 -->
<template>
  <div class="experiment-fullpage">
    <div class="back-nav">
      <el-button text @click="$emit('back')">
        <el-icon><ArrowLeft /></el-icon> 返回实验列表
      </el-button>
    </div>

    <div class="knowledge-section">
      <h2><el-icon :size="28" class="section-icon"><Share /></el-icon>图算法基础</h2>
      <div class="knowledge-content">
        <div class="knowledge-text">
          <h3>什么是图？</h3>
          <p>图（Graph）是由顶点（Vertex）和边（Edge）组成的数据结构，用于表示对象之间的关系。图可以是有向图或无向图，边可以有权重。</p>
          <h3>图的遍历算法</h3>
          <ul>
            <li><strong>深度优先搜索（DFS）</strong>：沿着一条路径尽可能深入地探索，直到无法继续才回溯</li>
            <li><strong>广度优先搜索（BFS）</strong>：按层次遍历，先访问所有相邻节点，再访问下一层</li>
          </ul>
          <h3>最短路径算法</h3>
          <p>Dijkstra算法：用于在加权图中找到从起点到其他所有顶点的最短路径。</p>
        </div>
        <div class="knowledge-visual">
          <h4>遍历对比</h4>
          <div class="traverse-compare">
            <div class="compare-item">
              <div class="traverse-type">DFS</div>
              <div class="traverse-order">A → B → D → E → C</div>
              <div class="traverse-desc">深度优先</div>
            </div>
            <div class="compare-item">
              <div class="traverse-type">BFS</div>
              <div class="traverse-order">A → B → C → D → E</div>
              <div class="traverse-desc">广度优先</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="experiment-section">
      <h2><el-icon :size="28" class="section-icon"><Mouse /></el-icon>图算法可视化</h2>
      
      <div class="graph-controls">
        <el-select v-model="selectedAlgorithm" placeholder="选择算法" style="width: 180px;">
          <el-option label="深度优先搜索 (DFS)" value="dfs" />
          <el-option label="广度优先搜索 (BFS)" value="bfs" />
          <el-option label="Dijkstra最短路径" value="dijkstra" />
        </el-select>
        <el-select v-model="startNode" placeholder="起始节点" style="width: 120px; margin-left: 10px;">
          <el-option v-for="node in nodes" :key="node.id" :label="node.label" :value="node.id" />
        </el-select>
        <el-select v-if="selectedAlgorithm === 'dijkstra'" v-model="endNode" placeholder="目标节点" style="width: 120px; margin-left: 10px;">
          <el-option v-for="node in nodes" :key="node.id" :label="node.label" :value="node.id" />
        </el-select>
        <el-button type="primary" @click="runAlgorithm" :disabled="isRunning" style="margin-left: 10px;">开始遍历</el-button>
        <el-button @click="resetGraph">重置</el-button>
        <el-button @click="generateRandomGraph">随机生成</el-button>
      </div>

      <div class="graph-visualization">
        <svg class="graph-svg" :viewBox="`0 0 ${svgWidth} ${svgHeight}`">
          <!-- 边 -->
          <g v-for="(edge, idx) in edges" :key="'edge-'+idx">
            <line 
              :x1="getNode(edge.source).x" :y1="getNode(edge.source).y"
              :x2="getNode(edge.target).x" :y2="getNode(edge.target).y"
              :stroke="edge.highlighted ? '#f59e0b' : '#94a3b8'"
              :stroke-width="edge.highlighted ? 4 : 2"
            />
            <text 
              :x="(getNode(edge.source).x + getNode(edge.target).x) / 2"
              :y="(getNode(edge.source).y + getNode(edge.target).y) / 2"
              text-anchor="middle"
              fill="#64748b"
              font-size="12"
              dy="-5"
            >{{ edge.weight }}</text>
          </g>
          <!-- 节点 -->
          <g v-for="node in nodes" :key="'node-'+node.id">
            <circle 
              :cx="node.x" :cy="node.y" r="25"
              :fill="node.highlighted ? '#f59e0b' : (node.visited ? '#22c55e' : '#3b82f6')"
              stroke="white" stroke-width="3"
            />
            <text :x="node.x" :y="node.y" text-anchor="middle" dy="0.35em" fill="white" font-size="16" font-weight="bold">{{ node.label }}</text>
          </g>
        </svg>
      </div>

      <div class="algorithm-result" v-if="traverseResult.length > 0">
        <h4>遍历结果</h4>
        <div class="result-path">
          <span v-for="(node, idx) in traverseResult" :key="idx" class="path-node">
            {{ node }} <span v-if="idx < traverseResult.length - 1" class="arrow">→</span>
          </span>
        </div>
        <div v-if="shortestDistance !== null" class="shortest-info">
          最短路径长度: <strong>{{ shortestDistance }}</strong>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ArrowLeft, Share, Mouse } from '@element-plus/icons-vue'

const emit = defineEmits(['back', 'complete'])

const svgWidth = 800
const svgHeight = 400
const nodes = ref([])
const edges = ref([])
const selectedAlgorithm = ref('dfs')
const startNode = ref('')
const endNode = ref('')
const isRunning = ref(false)
const traverseResult = ref([])
const shortestDistance = ref(null)

const generateRandomGraph = () => {
  const nodeCount = 6
  nodes.value = []
  edges.value = []
  
  // 生成节点
  for (let i = 0; i < nodeCount; i++) {
    const angle = (i / nodeCount) * 2 * Math.PI - Math.PI / 2
    const radius = 150
    nodes.value.push({
      id: `node-${i}`,
      label: String.fromCharCode(65 + i),
      x: svgWidth / 2 + radius * Math.cos(angle),
      y: svgHeight / 2 + radius * Math.sin(angle),
      visited: false,
      highlighted: false
    })
  }
  
  // 生成边
  const edgeSet = new Set()
  for (let i = 0; i < nodeCount; i++) {
    const connections = Math.floor(Math.random() * 2) + 1
    for (let j = 0; j < connections; j++) {
      const target = Math.floor(Math.random() * nodeCount)
      if (target !== i) {
        const edgeKey = [i, target].sort().join('-')
        if (!edgeSet.has(edgeKey)) {
          edgeSet.add(edgeKey)
          edges.value.push({
            source: `node-${i}`,
            target: `node-${target}`,
            weight: Math.floor(Math.random() * 10) + 1,
            highlighted: false
          })
        }
      }
    }
  }
  
  startNode.value = nodes.value[0].id
  endNode.value = nodes.value[nodes.value.length - 1].id
}

const getNode = (id) => nodes.value.find(n => n.id === id)

const resetGraph = () => {
  nodes.value.forEach(n => {
    n.visited = false
    n.highlighted = false
  })
  edges.value.forEach(e => {
    e.highlighted = false
  })
  traverseResult.value = []
  shortestDistance.value = null
}

const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms))

const runAlgorithm = async () => {
  if (!startNode.value) return
  
  isRunning.value = true
  resetGraph()
  traverseResult.value = []
  
  if (selectedAlgorithm.value === 'dfs') {
    await runDFS(startNode.value)
  } else if (selectedAlgorithm.value === 'bfs') {
    await runBFS(startNode.value)
  } else if (selectedAlgorithm.value === 'dijkstra') {
    await runDijkstra(startNode.value, endNode.value)
  }
  
  isRunning.value = false
  emit('complete')
}

const runDFS = async (startId) => {
  const visited = new Set()
  
  const dfs = async (nodeId) => {
    if (visited.has(nodeId)) return
    
    visited.add(nodeId)
    const node = getNode(nodeId)
    node.highlighted = true
    traverseResult.value.push(node.label)
    await sleep(800)
    node.highlighted = false
    node.visited = true
    
    // 找到相邻节点
    const neighbors = edges.value
      .filter(e => e.source === nodeId || e.target === nodeId)
      .map(e => e.source === nodeId ? e.target : e.source)
    
    for (const neighbor of neighbors) {
      if (!visited.has(neighbor)) {
        // 高亮边
        const edge = edges.value.find(e => 
          (e.source === nodeId && e.target === neighbor) || 
          (e.source === neighbor && e.target === nodeId)
        )
        if (edge) {
          edge.highlighted = true
          await sleep(400)
          edge.highlighted = false
        }
        await dfs(neighbor)
      }
    }
  }
  
  await dfs(startId)
}

const runBFS = async (startId) => {
  const visited = new Set()
  const queue = [startId]
  visited.add(startId)
  
  while (queue.length > 0) {
    const nodeId = queue.shift()
    const node = getNode(nodeId)
    node.highlighted = true
    traverseResult.value.push(node.label)
    await sleep(800)
    node.highlighted = false
    node.visited = true
    
    // 找到相邻节点
    const neighbors = edges.value
      .filter(e => e.source === nodeId || e.target === nodeId)
      .map(e => e.source === nodeId ? e.target : e.source)
      .filter(n => !visited.has(n))
    
    for (const neighbor of neighbors) {
      visited.add(neighbor)
      queue.push(neighbor)
      
      // 高亮边
      const edge = edges.value.find(e => 
        (e.source === nodeId && e.target === neighbor) || 
        (e.source === neighbor && e.target === nodeId)
      )
      if (edge) {
        edge.highlighted = true
        await sleep(300)
        edge.highlighted = false
      }
    }
  }
}

const runDijkstra = async (startId, endId) => {
  const distances = {}
  const previous = {}
  const unvisited = new Set(nodes.value.map(n => n.id))
  
  nodes.value.forEach(n => {
    distances[n.id] = Infinity
    previous[n.id] = null
  })
  distances[startId] = 0
  
  while (unvisited.size > 0) {
    // 找到距离最小的未访问节点
    let current = null
    let minDistance = Infinity
    for (const nodeId of unvisited) {
      if (distances[nodeId] < minDistance) {
        minDistance = distances[nodeId]
        current = nodeId
      }
    }
    
    if (!current || minDistance === Infinity) break
    
    // 高亮当前节点
    const node = getNode(current)
    node.highlighted = true
    await sleep(600)
    node.highlighted = false
    node.visited = true
    unvisited.delete(current)
    
    if (current === endId) break
    
    // 更新邻居距离
    const neighbors = edges.value.filter(e => e.source === current || e.target === current)
    for (const edge of neighbors) {
      const neighbor = edge.source === current ? edge.target : edge.source
      if (unvisited.has(neighbor)) {
        const alt = distances[current] + edge.weight
        if (alt < distances[neighbor]) {
          distances[neighbor] = alt
          previous[neighbor] = current
          
          // 高亮边
          edge.highlighted = true
          await sleep(400)
          edge.highlighted = false
        }
      }
    }
  }
  
  // 构建路径
  const path = []
  let current = endId
  while (current) {
    path.unshift(getNode(current).label)
    current = previous[current]
  }
  
  if (path.length > 1) {
    traverseResult.value = path
    shortestDistance.value = distances[endId]
  }
}

onMounted(() => {
  generateRandomGraph()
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
.traverse-compare { display: flex; flex-direction: column; gap: 15px; }
.compare-item { background: white; padding: 15px; border-radius: 8px; text-align: center; }
.traverse-type { font-size: 18px; font-weight: bold; color: #22c55e; margin-bottom: 8px; }
.traverse-order { font-size: 14px; color: #1e293b; margin-bottom: 5px; }
.traverse-desc { font-size: 12px; color: #64748b; }
.experiment-section { background: white; border-radius: 16px; padding: 30px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.experiment-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.graph-controls { display: flex; align-items: center; margin-bottom: 30px; flex-wrap: wrap; gap: 10px; }
.graph-visualization { background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; padding: 20px; height: 400px; }
.graph-svg { width: 100%; height: 100%; }
.algorithm-result { margin-top: 30px; padding: 20px; background: #f8fafc; border-radius: 12px; }
.algorithm-result h4 { font-size: 16px; color: #1e293b; margin-bottom: 15px; }
.result-path { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; font-size: 18px; }
.path-node { color: #22c55e; font-weight: bold; }
.arrow { color: #94a3b8; }
.shortest-info { margin-top: 15px; font-size: 16px; color: #64748b; }
.shortest-info strong { color: #22c55e; font-size: 20px; }
@media (max-width: 1200px) {
  .knowledge-content { grid-template-columns: 1fr; }
}
</style>
