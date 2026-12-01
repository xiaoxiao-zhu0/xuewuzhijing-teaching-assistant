<!-- 本实验页面由AI辅助生成 -->
<template>
  <div class="experiment-fullpage">
    <div class="back-nav">
      <el-button text @click="$emit('back')">
        <el-icon><ArrowLeft /></el-icon> 返回实验列表
      </el-button>
    </div>

    <div class="knowledge-section">
      <h2><el-icon :size="28" class="section-icon"><Connection /></el-icon>计算机网络基础</h2>
      <div class="knowledge-content">
        <div class="knowledge-text">
          <h3>什么是网络拓扑？</h3>
          <p>网络拓扑是指计算机网络中各个设备之间的连接方式和布局结构。常见的拓扑结构包括星型、总线型、环型和网状型。</p>
          <h3>OSI七层模型</h3>
          <ol>
            <li>物理层 - 传输比特流</li>
            <li>数据链路层 - 帧传输</li>
            <li>网络层 - 路由选择</li>
            <li>传输层 - 端到端连接</li>
            <li>会话层 - 会话管理</li>
            <li>表示层 - 数据格式转换</li>
            <li>应用层 - 用户接口</li>
          </ol>
        </div>
        <div class="knowledge-visual">
          <h4>常见拓扑结构</h4>
          <div class="topology-types">
            <div class="topology-item" :class="{ active: currentTopology === 'star' }" @click="currentTopology = 'star'">星型</div>
            <div class="topology-item" :class="{ active: currentTopology === 'bus' }" @click="currentTopology = 'bus'">总线型</div>
            <div class="topology-item" :class="{ active: currentTopology === 'ring' }" @click="currentTopology = 'ring'">环型</div>
            <div class="topology-item" :class="{ active: currentTopology === 'mesh' }" @click="currentTopology = 'mesh'">网状型</div>
          </div>
        </div>
      </div>
    </div>

    <div class="experiment-section">
      <h2><el-icon :size="28" class="section-icon"><Mouse /></el-icon>网络拓扑仿真</h2>
      
      <div class="network-controls">
        <el-button type="primary" @click="addDevice">添加设备</el-button>
        <el-button @click="clearNetwork">清空网络</el-button>
        <el-button type="success" @click="sendMultiplePackets" :disabled="!canSendPacket">批量发送数据包</el-button>
      </div>

      <div class="packet-config" v-if="devices.length >= 2">
        <div class="device-select-row">
          <div class="select-group">
            <label>源设备：</label>
            <el-select v-model="sourceDeviceId" placeholder="选择源设备" style="width: 150px">
              <el-option
                v-for="device in devices"
                :key="device.id"
                :label="device.name"
                :value="device.id"
              />
            </el-select>
          </div>
          <el-icon :size="20" class="arrow-icon"><Right /></el-icon>
          <div class="select-group">
            <label>目标设备：</label>
            <el-select v-model="targetDeviceId" placeholder="选择目标设备" style="width: 150px">
              <el-option
                v-for="device in devices"
                :key="device.id"
                :label="device.name"
                :value="device.id"
              />
            </el-select>
          </div>
        </div>
        <div class="packet-count-row">
          <label>发送数量：</label>
          <el-slider v-model="packetCount" :min="1" :max="10" :step="1" show-stops style="width: 200px; display: inline-block;" />
          <span class="packet-count-value">{{ packetCount }} 个</span>
        </div>
      </div>

      <div class="network-canvas" ref="networkCanvas">
        <svg class="network-svg" :viewBox="`0 0 ${canvasWidth} ${canvasHeight}`">
          <!-- 连接线 -->
          <line
            v-for="(link, index) in links"
            :key="'link-'+index"
            :x1="link.source.x + 30" :y1="link.source.y + 30"
            :x2="link.target.x + 30" :y2="link.target.y + 30"
            stroke="#22c55e" stroke-width="2"
          />
          <!-- 数据包动画 -->
          <circle
            v-for="packet in packets"
            :key="packet.id"
            :cx="packet.x + 30"
            :cy="packet.y + 30"
            r="6"
            :fill="packet.color"
          />
        </svg>

        <!-- 设备节点 -->
        <div
          v-for="device in devices"
          :key="device.id"
          class="network-device"
          :style="{ left: device.x + 'px', top: device.y + 'px' }"
          :class="{ selected: selectedDevice?.id === device.id, active: device.active }"
          @click="selectDevice(device)"
          @mousedown="startDrag($event, device)"
        >
          <el-icon :size="24"><component :is="device.icon" /></el-icon>
          <span class="device-label">{{ device.name }}</span>
          <span class="device-ip">{{ device.ip }}</span>
        </div>
      </div>

      <div class="device-info" v-if="selectedDevice">
        <h4>设备信息</h4>
        <p><strong>名称:</strong> {{ selectedDevice.name }}</p>
        <p><strong>IP地址:</strong> {{ selectedDevice.ip }}</p>
        <p><strong>MAC地址:</strong> {{ selectedDevice.mac }}</p>
        <p><strong>类型:</strong> {{ selectedDevice.type }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { ArrowLeft, Connection, Mouse, Monitor, Printer, Link, OfficeBuilding, Right } from '@element-plus/icons-vue'

const emit = defineEmits(['back', 'complete'])

const currentTopology = ref('star')
const canvasWidth = 800
const canvasHeight = 400
const devices = ref([])
const links = ref([])
const selectedDevice = ref(null)
const packets = ref([])
const sourceDeviceId = ref(null)
const targetDeviceId = ref(null)
const packetCount = ref(3)

let deviceIdCounter = 1
let isDragging = false
let dragDevice = null

const canSendPacket = computed(() => {
  return devices.value.length >= 2 && sourceDeviceId.value && targetDeviceId.value && sourceDeviceId.value !== targetDeviceId.value
})

const deviceTypes = [
  { icon: 'Monitor', name: '计算机', type: 'PC' },
  { icon: 'Printer', name: '打印机', type: 'Printer' },
  { icon: 'Link', name: '路由器', type: 'Router' },
  { icon: 'OfficeBuilding', name: '交换机', type: 'Switch' }
]

const generateIP = () => `192.168.1.${deviceIdCounter + 10}`
const generateMAC = () => `00:1A:2B:${Math.floor(Math.random()*255).toString(16).padStart(2,'0')}:${Math.floor(Math.random()*255).toString(16).padStart(2,'0')}:${Math.floor(Math.random()*255).toString(16).padStart(2,'0')}`

const addDevice = () => {
  const typeInfo = deviceTypes[Math.floor(Math.random() * deviceTypes.length)]
  const device = {
    id: deviceIdCounter++,
    name: `${typeInfo.name}${deviceIdCounter}`,
    type: typeInfo.type,
    icon: typeInfo.icon,
    ip: generateIP(),
    mac: generateMAC(),
    x: 100 + Math.random() * 600,
    y: 100 + Math.random() * 200,
    active: false
  }
  devices.value.push(device)
  updateLinks()
}

const clearNetwork = () => {
  devices.value = []
  links.value = []
  selectedDevice.value = null
}

const selectDevice = (device) => {
  selectedDevice.value = device
}

const startDrag = (e, device) => {
  isDragging = true
  dragDevice = device
  e.preventDefault()
}

const handleMouseMove = (e) => {
  if (!isDragging || !dragDevice) return
  const rect = document.querySelector('.network-canvas').getBoundingClientRect()
  dragDevice.x = Math.max(30, Math.min(canvasWidth - 30, e.clientX - rect.left))
  dragDevice.y = Math.max(30, Math.min(canvasHeight - 30, e.clientY - rect.top))
  updateLinks()
}

const handleMouseUp = () => {
  isDragging = false
  dragDevice = null
}

const updateLinks = () => {
  links.value = []
  if (devices.value.length < 2) return
  
  // 根据拓扑类型创建连接
  if (currentTopology.value === 'star' && devices.value.length > 1) {
    // 星型：所有设备连接到第一个设备（中心）
    const center = devices.value[0]
    for (let i = 1; i < devices.value.length; i++) {
      links.value.push({ source: center, target: devices.value[i] })
    }
  } else if (currentTopology.value === 'bus') {
    // 总线型：设备依次连接
    for (let i = 0; i < devices.value.length - 1; i++) {
      links.value.push({ source: devices.value[i], target: devices.value[i + 1] })
    }
  } else if (currentTopology.value === 'ring') {
    // 环型：首尾相连
    for (let i = 0; i < devices.value.length; i++) {
      links.value.push({ 
        source: devices.value[i], 
        target: devices.value[(i + 1) % devices.value.length] 
      })
    }
  } else if (currentTopology.value === 'mesh') {
    // 网状：每两个设备都连接
    for (let i = 0; i < devices.value.length; i++) {
      for (let j = i + 1; j < devices.value.length; j++) {
        links.value.push({ source: devices.value[i], target: devices.value[j] })
      }
    }
  }
}

const packetColors = ['#f59e0b', '#ef4444', '#3b82f6', '#8b5cf6', '#10b981', '#f97316', '#06b6d4', '#ec4899', '#84cc16', '#6366f1']

const sendMultiplePackets = async () => {
  if (!canSendPacket.value) return

  const source = devices.value.find(d => d.id === sourceDeviceId.value)
  const target = devices.value.find(d => d.id === targetDeviceId.value)

  if (!source || !target) return

  source.active = true

  // 创建多个数据包，间隔100ms发送
  for (let i = 0; i < packetCount.value; i++) {
    setTimeout(() => {
      animatePacket(source, target, i)
    }, i * 200)
  }

  // 所有数据包发送完成后
  setTimeout(() => {
    source.active = false
    target.active = false
    emit('complete')
  }, packetCount.value * 200 + 1500)
}

const animatePacket = async (source, target, index) => {
  const packetId = Date.now() + index
  const packet = {
    id: packetId,
    x: source.x,
    y: source.y,
    color: packetColors[index % packetColors.length]
  }
  packets.value.push(packet)

  const steps = 40
  for (let i = 0; i <= steps; i++) {
    packet.x = source.x + (target.x - source.x) * (i / steps)
    packet.y = source.y + (target.y - source.y) * (i / steps)
    await new Promise(r => setTimeout(r, 25))
  }

  // 到达目标
  if (index === packetCount.value - 1) {
    target.active = true
  }

  // 移除数据包
  setTimeout(() => {
    const idx = packets.value.findIndex(p => p.id === packetId)
    if (idx > -1) packets.value.splice(idx, 1)
  }, 300)
}

onMounted(() => {
  // 添加初始设备
  addDevice()
  addDevice()
  addDevice()
  window.addEventListener('mousemove', handleMouseMove)
  window.addEventListener('mouseup', handleMouseUp)
})

onUnmounted(() => {
  window.removeEventListener('mousemove', handleMouseMove)
  window.removeEventListener('mouseup', handleMouseUp)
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
.knowledge-text ol { padding-left: 20px; color: #64748b; line-height: 2; }
.knowledge-visual { background: #f8fafc; border-radius: 12px; padding: 20px; }
.knowledge-visual h4 { font-size: 14px; color: #1e293b; margin-bottom: 15px; text-align: center; }
.topology-types { display: flex; flex-direction: column; gap: 10px; }
.topology-item { padding: 12px; background: white; border-radius: 8px; text-align: center; cursor: pointer; transition: all 0.3s; border: 2px solid transparent; }
.topology-item:hover, .topology-item.active { border-color: #22c55e; background: #f0fdf4; color: #16a34a; }
.experiment-section { background: white; border-radius: 16px; padding: 30px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); }
.experiment-section h2 { font-size: 22px; color: #1e293b; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
.network-controls { display: flex; gap: 10px; margin-bottom: 15px; }
.packet-config { background: #f8fafc; border-radius: 12px; padding: 15px 20px; margin-bottom: 20px; border: 1px solid #e2e8f0; }
.device-select-row { display: flex; align-items: center; gap: 15px; margin-bottom: 15px; }
.select-group { display: flex; align-items: center; gap: 8px; }
.select-group label { font-size: 14px; color: #64748b; font-weight: 500; }
.arrow-icon { color: #22c55e; }
.packet-count-row { display: flex; align-items: center; gap: 15px; }
.packet-count-row label { font-size: 14px; color: #64748b; font-weight: 500; }
.packet-count-value { font-size: 14px; color: #22c55e; font-weight: 600; min-width: 50px; }
.network-canvas { position: relative; height: 400px; background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; border: 2px solid #e2e8f0; overflow: hidden; }
.network-svg { position: absolute; top: 0; left: 0; width: 100%; height: 100%; }
.network-device { position: absolute; width: 60px; height: 60px; background: white; border-radius: 12px; display: flex; flex-direction: column; align-items: center; justify-content: center; cursor: pointer; box-shadow: 0 2px 8px rgba(0,0,0,0.1); transition: all 0.3s; border: 2px solid transparent; }
.network-device:hover { border-color: #22c55e; transform: scale(1.1); }
.network-device.selected { border-color: #22c55e; background: #f0fdf4; }
.network-device.active { animation: pulse 1s infinite; }
@keyframes pulse { 0%, 100% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0.4); } 50% { box-shadow: 0 0 0 10px rgba(34, 197, 94, 0); } }
.device-label { font-size: 10px; color: #1e293b; margin-top: 2px; }
.device-ip { font-size: 8px; color: #64748b; }
.device-info { margin-top: 20px; padding: 20px; background: #f8fafc; border-radius: 12px; }
.device-info h4 { font-size: 16px; color: #1e293b; margin-bottom: 12px; }
.device-info p { font-size: 14px; color: #64748b; margin-bottom: 8px; }
@media (max-width: 1200px) {
  .knowledge-content { grid-template-columns: 1fr; }
}
</style>
