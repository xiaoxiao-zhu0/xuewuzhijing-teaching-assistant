<template>
  <div v-loading="loading" class="history-page workspace-page" :aria-busy="loading">
    <section class="page-intro">
      <div>
        <h1>接着上次的想法</h1>
        <p>回顾对话与关联课件，随时继续备课。</p>
      </div>
      <div class="hero-stats">
        <span>{{ dialogueList.length }} 段对话 · {{ coursewareSessions }} 段含课件</span>
        <el-button text @click="fetchDialogueList">刷新</el-button>
      </div>
    </section>

    <p v-if="loadError" class="inline-alert" role="alert">{{ loadError }}<el-button text @click="fetchDialogueList">重试</el-button></p>
    <div v-if="!loading && !loadError && !dialogueList.length" class="quiet-empty history-empty"><el-icon><ChatLineRound /></el-icon><h3>还没有历史对话</h3><p>在对话中梳理教学想法，完成后可以回到这里继续。</p><el-button @click="router.push('/ai-dialogue')">开始对话</el-button></div>
    <div v-else-if="dialogueList.length" class="history-grid">
      <section class="archive-panel">
        <div class="panel-head">
          <div class="panel-title">会话档案</div>
          <span class="archive-count">{{ filteredDialogues.length }}</span>
        </div>
        <el-input v-model="filter" clearable placeholder="搜索对话标题…" aria-label="搜索历史对话" :prefix-icon="Search" />

        <div v-if="filteredDialogues.length === 0" class="empty-state">
          没有匹配的对话，换个关键词试试。
        </div>

        <div v-else class="archive-list">
          <button
            v-for="item in filteredDialogues"
            :key="item.id"
            type="button"
            :class="['archive-card', { active: selectedDialogueId === item.id }]"
            @click="selectDialogue(item.id)"
          >
            <div class="archive-top">
              <div class="archive-title">{{ item.topic }}</div>
              <span class="archive-time">{{ formatTime(item.createTime) }}</span>
            </div>
            <div class="archive-meta">
              <span>{{ item.messageCount }} 条消息</span>
              <span>{{ item.coursewares.length }} 个产物</span>
            </div>
            <div class="archive-tags">
              <span v-if="item.hasCourseware" class="soft-tag accent">已产出课件</span>
            </div>
          </button>
        </div>
      </section>

      <section class="detail-panel" :aria-busy="detailLoading">
        <el-skeleton v-if="detailLoading" :rows="6" animated />
        <div v-else-if="detailError" class="empty-state detail-empty" role="alert">{{ detailError }}<el-button @click="selectDialogue(selectedDialogueId)">重试</el-button></div>
        <div v-else-if="!currentDialogue" class="empty-state detail-empty">
          选择左侧任意一段会话，这里会显示消息流、关联课件和恢复操作。
        </div>

        <template v-else>
          <div class="detail-head">
            <div>
              <div class="detail-title">{{ currentDialogue.title || currentDialogue.session_id }}</div>
              <div class="detail-subtitle">
                {{ formatTime(currentDialogue.created_at) }} · {{ currentDialogue.messages?.length || 0 }} 条消息
              </div>
            </div>
            <div class="detail-actions">
              <el-button @click="restoreDialogue">继续对话</el-button>
              <el-button type="danger" plain @click="deleteDialogue(currentDialogue.id)">删除</el-button>
            </div>
          </div>

          <div class="artifact-section">
            <div class="section-label">关联产物</div>
            <div v-if="!currentDialogue.coursewares?.length" class="empty-inline">这段会话暂时没有关联课件或教案。</div>
            <div v-else class="artifact-list">
              <div v-for="item in currentDialogue.coursewares" :key="item.courseware_id" class="artifact-card">
                <div>
                  <div class="artifact-title">{{ item.title }}</div>
                </div>
                <div class="artifact-actions">
                  <el-button size="small" @click="openPreview(item.courseware_id)">预览</el-button>
                  <el-button
                    v-if="item.has_simulate_class"
                    size="small"
                    type="primary"
                    plain
                    @click="openSimulate(item.courseware_id)"
                  >
                    模拟课堂
                  </el-button>
                </div>
              </div>
            </div>
          </div>

          <div class="message-section">
            <div class="section-label">消息回放</div>
            <div class="message-stream">
              <article
                v-for="message in currentDialogue.messages || []"
                :key="message.id"
                :class="['message-card', message.role === 'assistant' ? 'ai' : 'user']"
              >
                <div class="avatar">
                  <div v-if="message.role === 'assistant'" class="emoji-avatar ai-avatar">AI</div>
                  <div v-else class="emoji-avatar user-avatar">你</div>
                </div>
                <div class="bubble">
                  <div class="bubble-text">{{ message.content }}</div>
                </div>
              </article>
            </div>
          </div>
        </template>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ChatLineRound, Search } from '@element-plus/icons-vue'
import axios from 'axios'
import { API_BASE } from '../config/api'

const getCurrentUsername = () => {
  try {
    const info = JSON.parse(window.sessionStorage.getItem('userInfo') || '{}')
    return info.username || 'guest'
  } catch {
    return 'guest'
  }
}

// 获取或创建游客唯一ID
const getGuestId = () => {
  let guestId = window.localStorage.getItem('guestId')
  if (!guestId) {
    guestId = 'guest_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
    window.localStorage.setItem('guestId', guestId)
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
const CHAT_STORAGE_KEY = scopedKey('aiDialogueDraftV2:general')
const SIMULATE_COURSEWARE_KEY = scopedKey('simulateCoursewareId')

const router = useRouter()
const dialogueList = ref([])
const loading = ref(false), loadError = ref('')
const filter = ref('')
const filteredDialogues = computed(() => dialogueList.value.filter(item => item.topic.toLowerCase().includes(filter.value.trim().toLowerCase())))
const selectedDialogueId = ref(null)
const currentDialogue = ref(null)
const detailLoading = ref(false), detailError = ref('')
let detailVersion = 0

const coursewareSessions = computed(() => dialogueList.value.filter(item => item.hasCourseware).length)

const mapDialogueRow = d => ({
  id: d.id,
  sessionId: d.session_id || `session-${d.id}`,
  topic: d.title || d.session_id || `会话 ${d.id}`,
  createTime: d.created_at || '',
  messageCount: d.message_count ?? 0,
  hasCourseware: Boolean(d.has_courseware),
  coursewares: Array.isArray(d.coursewares) ? d.coursewares : []
})

const formatTime = value => {
  if (!value) return '时间未知'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

const fetchDialogueList = async () => {
  if (loading.value) return
  loading.value = true
  loadError.value = ''
  try {
    const response = await axios.get(`${API_BASE}/dialogue/list`)
    if (response.data.code !== 0) {
      throw new Error(response.data.detail || response.data.message || '获取历史对话失败')
    }
    dialogueList.value = (response.data.data || []).map(mapDialogueRow)
    if (!dialogueList.value.length) {
      currentDialogue.value = null
      selectedDialogueId.value = null
      return
    }
    const nextId = selectedDialogueId.value && dialogueList.value.some(item => item.id === selectedDialogueId.value)
      ? selectedDialogueId.value
      : dialogueList.value[0].id
    await selectDialogue(nextId)
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || '获取历史对话失败'
    loadError.value = detail
  } finally {
    loading.value = false
  }
}

const selectDialogue = async id => {
  if (!id) return
  const version = ++detailVersion
  selectedDialogueId.value = id
  currentDialogue.value = null
  detailLoading.value = true
  detailError.value = ''
  try {
    const response = await axios.get(`${API_BASE}/dialogue/detail/${id}`)
    if (response.data.code !== 0) {
      throw new Error(response.data.detail || response.data.message || '获取对话详情失败')
    }
    if (version === detailVersion) currentDialogue.value = response.data.data
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || '获取对话详情失败'
    if (version === detailVersion) detailError.value = detail
  } finally {
    if (version === detailVersion) detailLoading.value = false
  }
}

const restoreDialogue = () => {
  if (!currentDialogue.value) return
  const messages = (currentDialogue.value.messages || []).map(message => ({
    id: message.id || Math.random(),
    sender: message.role === 'assistant' ? 'ai' : 'user',
    text: message.content || '',
    attachments: []
  }))
  const conversationHistory = (currentDialogue.value.messages || []).map(message => ({
    role: message.role,
    content: message.content || ''
  }))

  window.sessionStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify({
    messages: messages.length ? messages : [{
      id: 1,
      sender: 'ai',
      text: '你好，我会先帮你梳理教学目标和资料，再把对话结果用于生成 PPT 或教案。可通过全屏预览查看和修改课件。',
      attachments: []
    }],
    conversationHistory,
    sessionId: currentDialogue.value.session_id || '',
    lastCoursewareId: currentDialogue.value.coursewares?.[0]?.courseware_id || '',
    lastFusionData: null,
    teachingElements: null,
    parsedRefs: [],
    previewData: null,
    previewMode: 'ppt',
    previewImageStatus: 'idle',
    previewImageMessage: '',
    inputMessage: '',
    messageSeed: messages.length + 1
  }))
  router.push('/ai-dialogue')
}

const openPreview = coursewareId => {
  router.push({ path: '/ai-dialogue', query: { preview: coursewareId } })
}

const openSimulate = coursewareId => {
  window.localStorage.setItem(SIMULATE_COURSEWARE_KEY, coursewareId)
  router.push('/simulate-class')
}

const deleteDialogue = async id => {
  try {
    await ElMessageBox.confirm('删除后将移除这段历史会话记录，是否继续？', '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
    const response = await axios.delete(`${API_BASE}/dialogue/delete/${id}`)
    if (response.data.code !== 0) {
      throw new Error(response.data.detail || response.data.message || '删除失败')
    }
    ElMessage.success('已删除历史会话')
    await fetchDialogueList()
  } catch (error) {
    if (error === 'cancel' || error === 'close') return
    const detail = error.response?.data?.detail || error.message || '删除失败'
    ElMessage.error(detail)
  }
}

onMounted(fetchDialogueList)
onUnmounted(() => { detailVersion++ })
</script>

<style scoped src="../styles/history.css"></style>
