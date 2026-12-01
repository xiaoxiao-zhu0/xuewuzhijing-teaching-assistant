<template>
  <div class="chat-page" :class="{ 'is-welcome': isWelcomeState }">
    <div class="chat-shell">
      <section class="messages-panel">
        <div ref="chatMessagesRef" class="messages-list">
          <div v-if="isWelcomeState" class="welcome-hero">
            <h3>需要我帮你准备什么？</h3>
          </div>

          <template v-else>
            <article v-for="message in messages" :key="message.id" :class="['message-card', message.sender]">
              <div class="bubble">
                <div class="bubble-text">{{ message.text }}</div>
                <details v-if="message.sources?.length" class="message-sources"><summary>引用来源 · {{ message.sources.length }}</summary><ol><li v-for="source in message.sources" :key="source.number"><span>[{{ source.number }}] {{ source.filename }}</span><small>{{ source.location }}</small></li></ol></details>
                <div v-if="message.attachments?.length" class="attachments">
                  <el-tag
                    v-for="attachment in message.attachments"
                    :key="attachment.name + (attachment.url || attachment.coursewareId || '')"
                    class="attachment-tag"
                    :type="attachment.type === 'ppt' ? 'success' : attachment.type === 'doc' ? 'warning' : 'info'"
                    @click="handleAttachment(attachment)"
                  >
                    {{ attachment.name }}
                  </el-tag>
                </div>
                <div class="bubble-actions" v-if="message.sender === 'ai'">
                  <el-button text size="small" @click="copyMessage(message.text)">
                    <el-icon><DocumentCopy /></el-icon>
                    复制
                  </el-button>
                  <el-button text size="small" :disabled="isSending" @click="regenerateMessage(message)">
                    <el-icon><Refresh /></el-icon>
                    重新生成
                  </el-button>
                </div>
              </div>
            </article>
          </template>
        </div>
      </section>
    </div>

    <div class="composer">
      <div class="prompt-box">
        <div v-if="parsedRefs.length" class="resource-strip" aria-label="本次引用的资料">
          <el-tag v-for="(refItem, index) in parsedRefs" :key="refItem.asset_id || refItem.name" closable effect="plain" class="resource-tag" @close="deleteRefItem(index)">
            <el-icon><Document /></el-icon>{{ refItem.name }}
          </el-tag>
        </div>
        <div v-if="isVoiceRecording" class="voice-tip">
          <span class="voice-dot"></span>
          <span>{{ voiceStatusText }}</span>
          <button class="voice-stop" type="button" @click="stopVoiceInput">停止</button>
        </div>

        <el-input
          ref="composerInput"
          v-model="inputMessage"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 6 }"
          resize="none"
          placeholder="输入你的教学想法…"
          aria-label="教学需求"
          @keydown.enter.exact="handleComposerEnter"
        />

        <div class="composer-toolbar">
          <div class="upload-group">
            <el-popover v-model:visible="uploadMenuVisible" trigger="click" placement="top-start" :width="220" popper-class="chat-tools-popover">
              <template #reference>
                <button class="composer-icon" type="button" aria-label="添加资料" title="添加资料" :aria-expanded="uploadMenuVisible"><el-icon><Plus /></el-icon></button>
              </template>
              <div class="upload-menu-panel" role="menu" aria-label="选择上传资料类型" @click="uploadMenuVisible = false">
                <el-upload :show-file-list="false" :auto-upload="false" accept=".txt,.md,.csv" @change="file => uploadAndParse(file.raw, '文本')">
                  <button class="upload-option" type="button" role="menuitem"><el-icon><Document /></el-icon>文本 / Markdown</button>
                </el-upload>
                <el-upload :show-file-list="false" :auto-upload="false" accept=".ppt,.pptx" @change="file => uploadAndParse(file.raw, 'PPT')">
                  <button class="upload-option" type="button" role="menuitem">
                    <el-icon><Document /></el-icon>
                    PPT
                  </button>
                </el-upload>
                <el-upload :show-file-list="false" :auto-upload="false" accept=".doc,.docx" @change="file => uploadAndParse(file.raw, 'Word')">
                  <button class="upload-option" type="button" role="menuitem">
                    <el-icon><Document /></el-icon>
                    Word
                  </button>
                </el-upload>
                <el-upload :show-file-list="false" :auto-upload="false" accept=".pdf" @change="file => uploadAndParse(file.raw, 'PDF')">
                  <button class="upload-option" type="button" role="menuitem">
                    <el-icon><Document /></el-icon>
                    PDF
                  </button>
                </el-upload>
                <el-upload :show-file-list="false" :auto-upload="false" accept=".png,.jpg,.jpeg,.gif" @change="file => uploadAndParse(file.raw, '图片')">
                  <button class="upload-option" type="button" role="menuitem">
                    <el-icon><Picture /></el-icon>
                    图片
                  </button>
                </el-upload>
                <el-upload :show-file-list="false" :auto-upload="false" accept=".mp4,.mov,.avi,.mkv,.webm" @change="file => uploadAndParse(file.raw, '视频')">
                  <button class="upload-option" type="button" role="menuitem">
                    <el-icon><VideoCamera /></el-icon>
                    视频
                  </button>
                </el-upload>
                <div class="menu-divider"></div>
                <button class="upload-option" type="button" role="menuitem" @click="sourceManagerVisible = true"><el-icon><FolderOpened /></el-icon>资料与课件</button>
              </div>
            </el-popover>
            <el-popover v-model:visible="settingsVisible" trigger="click" placement="top-start" :width="310" popper-class="chat-tools-popover">
              <template #reference>
                <button class="composer-icon" type="button" aria-label="对话设置" title="对话设置" :aria-expanded="settingsVisible"><el-icon><Operation /></el-icon></button>
              </template>
              <div class="chat-settings">
                <h4>对话设置</h4>
                <div class="setting-row"><label for="knowledge-toggle">检索我的资料</label><el-switch id="knowledge-toggle" v-model="useKnowledge" aria-label="检索我的资料" /></div>
                <button class="scope-button" type="button" @click="settingsVisible = false; sourceManagerVisible = true"><span>{{ selectedKnowledgeIds === null ? '我的全部资料' : `已选 ${selectedKnowledgeIds.length} 份资料` }}</span><el-icon><ArrowRight /></el-icon></button>
                <div v-if="serviceMode === 'api'" class="setting-row"><label for="external-toggle">允许发送检索原文</label><el-switch id="external-toggle" v-model="allowExternalSources" aria-label="允许将资料用于在线模型" /></div>
                <div class="settings-details"><span>{{ modeLabel }}</span><span v-if="spaceLabel">{{ spaceLabel }}</span></div>
                <el-button text @click="settingsVisible = false; modelVisible = true">模型与免费 API</el-button>
                <p>{{ serviceMode === 'api' ? '输入、对话历史和生成需求会发送至在线模型。资料开关仅控制额外的检索原文。' : serviceMode === 'local' ? '使用本机模型，请核对生成内容与引用。' : serviceMode === 'offline' ? '词法检索与教学模板，不调用在线模型。生成内容需教师核对。' : '正在确认服务模式，确认前暂不发送内容。' }}</p>
              </div>
            </el-popover>
            <button v-if="previewData" class="preview-shortcut" type="button" aria-label="全屏预览" @click="openFullscreenPreview()"><el-icon><Document /></el-icon><span>课件</span></button>
          </div>

          <div class="action-group">
            <button v-if="isStreaming" class="stop-generation" type="button" aria-label="停止生成" @click="stopGeneration">停止生成</button>
            <button type="button" class="composer-icon voice-btn" :class="{ recording: isVoiceRecording }" :aria-label="isVoiceRecording ? '停止语音输入' : '语音输入'" :title="isVoiceRecording ? '停止语音输入' : '语音输入'" @click="isVoiceRecording ? stopVoiceInput() : startVoiceInput()">
              <el-icon><Mic /></el-icon>
            </button>
            <button type="button" class="send-btn-custom" :aria-label="isSending ? '生成中' : '发送'" :title="isSending ? '生成中' : '发送（Enter）'" :disabled="isSending || serviceMode === 'loading' || !inputMessage.trim()" @click="sendMessage">
              <el-icon v-if="!isSending"><ArrowUp /></el-icon>
              <el-icon v-else class="is-loading"><Loading /></el-icon>
            </button>
          </div>
        </div>
      </div>
      <p v-if="serviceMode === 'api' || serviceMode === 'loading'" class="connection-notice" role="status">{{ serviceMode === 'api' ? '在线模型将接收输入与对话历史。检索原文需在设置中单独允许。' : '正在连接服务…' }}</p>

      <div v-if="isWelcomeState" class="example-prompts" aria-label="示例问题">
        <button
          v-for="prompt in quickPrompts"
          :key="prompt.label"
          class="example-prompt"
          type="button"
          @click="useQuickPrompt(prompt.text)"
        >
          <el-icon><component :is="prompt.icon" /></el-icon>
          <span>{{ prompt.label }}</span>
        </button>
      </div>
    </div>

    <el-dialog
      v-model="previewFullscreenVisible"
      title="课件全屏预览"
      fullscreen
      destroy-on-close
    >
      <div class="fullscreen-preview-wrap">
        <CoursewarePreviewWorkbench editable @updated="handleCoursewareUpdated"
          v-model:mode="previewFullscreenMode"
          :preview-data="previewData"
          :mode-options="previewModeOptions"
          :image-status="previewImageStatus"
          :image-message="previewImageMessage"
          title="全屏预览"
          empty-text="暂无可预览内容"
        />
      </div>
    </el-dialog>
    <SourceManager v-model="sourceManagerVisible" v-model:selected-ids="selectedKnowledgeIds" :is-guest="userStore.isGuestUser" @attach="attachAsset" @deleted="removeDeletedAsset" @open-courseware="openSavedCourseware" @courseware-deleted="clearDeletedCourseware" />
    <ModelConnection v-model="modelVisible" />
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ArrowUp, ArrowRight, DocumentCopy, Mic, Refresh, Document, Picture, VideoCamera, Loading, Plus, Operation, FolderOpened, Reading, DataAnalysis, MagicStick } from '@element-plus/icons-vue'
import { ElLoading, ElMessage, ElMessageBox } from 'element-plus'
import axios from 'axios'
import CoursewarePreviewWorkbench from '../components/CoursewarePreviewWorkbench.vue'
import SourceManager from '../components/SourceManager.vue'
import ModelConnection from '../components/ModelConnection.vue'
import { useUserStore } from '../stores/user'
import { API_BASE, publicUrl } from '../config/api'
import { authHeaders, sessionUrl } from '../config/session'
import { loadPptImages } from '../config/pptPreview'
const userStore = useUserStore()
const modelVisible = ref(false), isStreaming = ref(false)
let streamController = null
const stopGeneration = () => streamController?.abort()
const markInterrupted = (id, error) => {
  const stopped = error?.name === 'AbortError'
  updateMessage(id, target => {
    const notice = stopped ? '已停止生成，可点击重新生成。' : `本次回复未完成：${error.message || '请重试'}`
    target.text = target.received ? target.text + '\n\n' + notice : notice
    target.incomplete = true
  })
  if (!stopped && !viewDisposed) ElMessage.error(error.message || '回复未完成')
}

// 获取当前用户名，用于用户隔离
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

const getAuthHeaders = authHeaders
const withAuthQuery = sessionUrl
const route = useRoute()
const CHAT_STORAGE_KEY = scopedKey(`aiDialogueDraftV2:${route.query.project || 'general'}`)
const USER_METRICS_KEY = scopedKey('userMetricsV1')
const LAST_COURSEWARE_KEY = scopedKey('lastCoursewareId')
const SIMULATE_COURSEWARE_KEY = scopedKey('simulateCoursewareId')
const PENDING_FEEDBACK_KEY = scopedKey('pendingFeedback')
const PENDING_COURSEWARE_KEY = scopedKey('pendingCoursewareId')

const router = useRouter()
const currentProject = ref(null)
const saveProjectArtifact = async id => {
  if (!currentProject.value) return
  try {
    const p = currentProject.value
    const response = await axios.put(`${API_BASE}/projects/${p.id}`, { ...p, knowledge_ids: selectedKnowledgeIds.value,
      current_courseware_id: id, status: 'draft', expected_revision: p.revision })
    currentProject.value = response.data.data
  } catch { ElMessage.warning('课件已生成，但备课关联未保存；请保留课件编号并刷新任务') }
}

const chatMessagesRef = ref(null)
const inputMessage = ref('')
const composerInput = ref(null)
const uploadMenuVisible = ref(false)
const settingsVisible = ref(false)
let finishInitialization
let viewDisposed = false
const initialized = new Promise(resolve => { finishInitialization = resolve })
const isSending = ref(false)
const serviceMode = ref('loading')
const spaceLabel = ref('')
const serviceProfile = ref('legacy')
const sourceManagerVisible = ref(false)
const selectedKnowledgeIds = ref(null)
const attachAsset = item => {
  if (!parsedRefs.value.some(ref => ref.asset_id === item.asset_id)) parsedRefs.value.push({ asset_id: item.asset_id, name: item.filename, content: '' })
  ElMessage.success('已加入本次引用')
}
const removeDeletedAsset = id => { parsedRefs.value = parsedRefs.value.filter(item => item.asset_id !== id) }
const openSavedCourseware = async id => {
  try { if (await fetchCoursewarePreview(id)) { lastCoursewareId.value = id; previewFullscreenVisible.value = true } }
  catch { ElMessage.error('课件读取失败，请刷新资料管理后重试') }
}
const clearDeletedCourseware = id => {
  if (previewData.value?.courseware_id === id || lastCoursewareId.value === id) {
    previewVersion++
    previewData.value = null
    lastCoursewareId.value = ''
    previewFullscreenVisible.value = false
  }
}
const useKnowledge = ref(true)
const allowExternalSources = ref(false)
const modeLabel = computed(() => ({ offline: '免费离线演示', local: '本机模型', api: serviceProfile.value === 'free' ? '免费 API' : '在线模型' }[serviceMode.value] || '确认服务模式中'))
const isGeneratingPpt = ref(false)
const isGeneratingLesson = ref(false)
const isGeneratingGame = ref(false)
const isVoiceRecording = ref(false)
const voiceStatusText = ref('正在监听，请开始说话')
const sessionId = ref('')
const lastCoursewareId = ref('')
const lastFusionData = ref(null)
const teachingElements = ref(null)
const parsedRefs = ref([])
const conversationHistory = ref([])
const previewData = ref(null)
let previewVersion = 0
const handleCoursewareUpdated = data => {
  const version = ++previewVersion
  previewData.value = data
  refreshPptImages(data.courseware_id, version)
}
const previewMode = ref('ppt')
const previewFullscreenVisible = ref(false)
const previewFullscreenMode = ref('ppt')
const previewImageStatus = ref('idle')
const previewImageMessage = ref('')
const previewModeOptions = [
  { label: 'PPT', value: 'ppt' },
  { label: '教案', value: 'lesson' }
]
const messageSeed = ref(1)

const quickPrompts = [
  { label: '准备一节新课', text: '帮我设计一节 AI 通识课，请先和我确认授课对象、教学目标与时长。', icon: Reading },
  { label: '根据资料生成课件', text: '根据我上传的资料生成 20 分钟微课 PPT', icon: DataAnalysis },
  { label: '设计课堂活动', text: '帮我设计本节课的课堂活动和互动测验，请先确认课程主题。', icon: MagicStick }
]

const isWelcomeState = computed(() => {
  const onlyOpeningMessage = messages.value.length === 1 && messages.value[0]?.sender === 'ai'
  return onlyOpeningMessage && conversationHistory.value.length === 0
})

const useQuickPrompt = prompt => {
  inputMessage.value = prompt
  composerInput.value?.focus()
}
const handleComposerEnter = event => {
  if (event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  if (!isSending.value && inputMessage.value.trim()) sendMessage()
}

let voiceRecognition = null

const readUserMetrics = () => {
  try { const value = JSON.parse(window.localStorage.getItem(USER_METRICS_KEY) || '{}'); return value && typeof value === 'object' ? value : {} } catch { return {} }
}
const updateUserMetrics = patch => {
  const current = readUserMetrics()
  const next = {
    dialogues: Number(current.dialogues || 0),
    lesson_plans: Number(current.lesson_plans || 0),
    knowledge: Number(current.knowledge || 0),
    ...patch
  }
  try { window.localStorage.setItem(USER_METRICS_KEY, JSON.stringify(next)) } catch { /* Metrics must not block teaching actions. */ }
}

const messages = ref([
  {
    id: messageSeed.value++,
    sender: 'ai',
    text: '你好，我会先帮你梳理教学目标和资料，再把对话结果用于生成 PPT 或教案。可通过全屏预览查看和修改课件。',
    attachments: []
  }
])

const createInitialMessages = () => ([
  {
    id: 1,
    sender: 'ai',
    text: '你好，我会先帮你梳理教学目标和资料，再把对话结果用于生成 PPT 或教案。可通过全屏预览查看和修改课件。',
    attachments: []
  }
])

const scrollToBottom = async () => {
  await nextTick()
  if (chatMessagesRef.value) {
    chatMessagesRef.value.scrollTop = chatMessagesRef.value.scrollHeight
  }
}

const persistChatState = () => {
  window.sessionStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify({
    messages: messages.value,
    conversationHistory: conversationHistory.value,
    sessionId: sessionId.value,
    lastCoursewareId: lastCoursewareId.value,
    lastFusionData: lastFusionData.value,
    teachingElements: teachingElements.value,
    parsedRefs: parsedRefs.value,
    selectedKnowledgeIds: selectedKnowledgeIds.value,
    previewData: previewData.value,
    previewMode: previewMode.value,
    previewImageStatus: previewImageStatus.value,
    previewImageMessage: previewImageMessage.value,
    inputMessage: inputMessage.value,
    messageSeed: messageSeed.value
  }))
}

const startNewConversation = () => {
  inputMessage.value = ''
  isSending.value = false
  isGeneratingPpt.value = false
  isGeneratingLesson.value = false
  isGeneratingGame.value = false
  isVoiceRecording.value = false
  sessionId.value = ''
  lastCoursewareId.value = ''
  lastFusionData.value = null
  teachingElements.value = null
  parsedRefs.value = []
  conversationHistory.value = []
  previewVersion++
  previewData.value = null
  previewMode.value = 'ppt'
  previewImageStatus.value = 'idle'
  previewImageMessage.value = ''
  messageSeed.value = 2
  messages.value = createInitialMessages()
  window.sessionStorage.removeItem(CHAT_STORAGE_KEY)
  window.localStorage.removeItem(LAST_COURSEWARE_KEY)
  window.localStorage.removeItem(SIMULATE_COURSEWARE_KEY)
  window.localStorage.removeItem(PENDING_FEEDBACK_KEY)
  window.localStorage.removeItem(PENDING_COURSEWARE_KEY)
  scrollToBottom()
}

const requestNewConversation = async () => {
  await initialized
  if (viewDisposed) return
  if (isSending.value || isGeneratingPpt.value || isGeneratingLesson.value || isGeneratingGame.value) {
    ElMessage.info('请等待当前内容生成完成')
    return
  }
  if (!isWelcomeState.value || inputMessage.value.trim() || parsedRefs.value.length || previewData.value) {
    try {
      await ElMessageBox.confirm('将清空当前对话草稿，已保存的资料和课件仍会保留。', '开始新对话', { confirmButtonText: '开始新对话', cancelButtonText: '取消', type: 'warning' })
    } catch { return }
  }
  stopVoiceInput()
  startNewConversation()
  composerInput.value?.focus()
}
defineExpose({ startNewConversation: requestNewConversation })

const createMessage = (sender, text, attachments = []) => {
  const message = {
    id: messageSeed.value++,
    sender,
    text,
    attachments
  }
  messages.value.push(message)
  scrollToBottom()
  return message
}

const updateMessage = (id, updater) => {
  const target = messages.value.find(item => item.id === id)
  if (!target) return
  updater(target)
  scrollToBottom()
}

const buildTitle = () => conversationHistory.value[0]?.content?.slice(0, 30) || '教学会话'

const getRefsPayload = () => parsedRefs.value.map(item => ({ name: item.name, content: item.content }))

const deleteRefItem = (index) => {
  parsedRefs.value.splice(index, 1)
  ElMessage.success('已取消本次引用，原件保留在资料管理中')
}

const detectIntent = text => {
  const normalized = text.toLowerCase()
  return {
    wantsPpt: ['ppt', '课件', '幻灯片', '演示文稿', 'powerpoint'].some(keyword => normalized.includes(keyword)) || ['生成', '制作', '做一份', '设计'].some(keyword => text.includes(keyword)) && ['课堂', '课程', '教学', '微课'].some(keyword => text.includes(keyword)),
    wantsLesson: ['教案', 'lesson', 'word'].some(keyword => normalized.includes(keyword)),
    wantsRevise: ['修改', '优化', '调整', '重做', '再生成'].some(keyword => text.includes(keyword))
  }
}

const extractTeachingElements = async () => {
  if (!conversationHistory.value.length) {
    return null
  }
  try {
    const response = await axios.post(`${API_BASE}/intent/extract`, conversationHistory.value)
    if (response.data.code === 0) {
      teachingElements.value = response.data.data.elements || null
    }
  } catch (error) {
    console.warn('提取教学要素失败', error)
  }
  return teachingElements.value
}

const buildFusionPayload = async () => {
  if (!teachingElements.value) {
    await extractTeachingElements()
  }
  if (!teachingElements.value) {
    return null
  }

  const response = await axios.post(`${API_BASE}/fusion/generate_instruction`, {
    requirements: currentProject.value ? { ...teachingElements.value, ...currentProject.value } : teachingElements.value,
    conversation_history: conversationHistory.value,
    refs: getRefsPayload(),
    asset_ids: parsedRefs.value.map(item => item.asset_id).filter(Boolean),
    use_knowledge: useKnowledge.value,
    knowledge_ids: selectedKnowledgeIds.value,
    rag_chunks: [],
    allow_external_sources: allowExternalSources.value
  })

  if (response.data.code !== 0) {
    throw new Error(response.data.detail || response.data.message || '知识融合失败')
  }

  lastFusionData.value = response.data.data
  return response.data.data
}

const refreshPptImages = async (coursewareId, version) => {
  if (!previewData.value?.ppt_outline) {
    previewImageStatus.value = 'idle'
    previewImageMessage.value = ''
    return
  }
  const isCurrent = () => version === previewVersion && previewData.value?.courseware_id === coursewareId
  const images = await loadPptImages(coursewareId, isCurrent, (status, message) => {
    previewImageStatus.value = status
    previewImageMessage.value = message
  })
  if (images && isCurrent()) previewData.value = { ...previewData.value, preview_image_urls: images }
}

const fetchCoursewarePreview = async (coursewareId, preferredMode = 'ppt') => {
  const version = ++previewVersion
  let response
  try {
    response = await axios.get(`${API_BASE}/courseware/preview/${encodeURIComponent(coursewareId)}`, {
      headers: getAuthHeaders()
    })
  } catch (error) {
    if (version !== previewVersion) return
    refreshPptImages(previewData.value?.courseware_id, version)
    throw error
  }
  if (version !== previewVersion) return
  if (response.data.code !== 0) {
    throw new Error(response.data.detail || response.data.message || '预览数据获取失败')
  }

  const coursewareData = response.data.data
  previewData.value = coursewareData
  refreshPptImages(coursewareId, version)
  window.localStorage.setItem(LAST_COURSEWARE_KEY, coursewareId)
  if (coursewareData.ppt_outline) {
    window.localStorage.setItem(SIMULATE_COURSEWARE_KEY, coursewareId)
  } else if (window.localStorage.getItem(SIMULATE_COURSEWARE_KEY) === coursewareId) {
    window.localStorage.removeItem(SIMULATE_COURSEWARE_KEY)
  }
  if (preferredMode === 'lesson' && coursewareData.lesson_plan) {
    previewMode.value = 'lesson'
  } else if (coursewareData.ppt_outline) {
    previewMode.value = 'ppt'
  } else if (coursewareData.lesson_plan) {
    previewMode.value = 'lesson'
  }
  return coursewareData
}

const handleAttachment = attachment => {
  if (attachment.action === 'preview' && attachment.coursewareId) {
    fetchCoursewarePreview(attachment.coursewareId, attachment.previewKind).catch(error => {
      const detail = error.response?.data?.detail || error.message || '预览失败'
      ElMessage.error(detail)
    }).finally(() => {
      previewFullscreenMode.value = attachment.previewKind || 'ppt'
      previewFullscreenVisible.value = true
    })
    return
  }

  if (attachment.action === 'simulate' && attachment.coursewareId) {
    window.localStorage.setItem(SIMULATE_COURSEWARE_KEY, attachment.coursewareId)
    router.push('/simulate-class')
    return
  }

  if (attachment.url) {
    window.open(publicUrl(sessionUrl(attachment.url)), '_blank', 'noopener,noreferrer')
  }
}

const openFullscreenPreview = () => {
  if (!previewData.value) {
    ElMessage.warning('暂无可预览内容')
    return
  }
  previewFullscreenMode.value = previewMode.value || 'ppt'
  previewFullscreenVisible.value = true
}

const streamChat = async (placeholderId, history = conversationHistory.value) => {
  const controller = new AbortController()
  streamController = controller
  isStreaming.value = true
  let reader
  let fullText = '', complete = false
  try {
    const response = await fetch(`${API_BASE}/llm/chat_stream`, {
      method: 'POST', signal: controller.signal,
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ messages: history, topic: currentProject.value?.topic || '',
        use_knowledge: useKnowledge.value, knowledge_ids: selectedKnowledgeIds.value,
        allow_external_sources: allowExternalSources.value,
        asset_ids: parsedRefs.value.map(item => item.asset_id).filter(Boolean),
        session_id: sessionId.value, title: history?.[0]?.content?.slice(0, 30) || buildTitle() })
    })
    if (!response.ok || !response.body) {
      const data = await response.json().catch(() => ({}))
      throw new Error(typeof data.detail === 'string' ? data.detail : '对话服务未完成请求，请重试')
    }
    reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true })
      buffer = buffer.replace(/\r\n/g, '\n')
      const events = buffer.split('\n\n')
      buffer = events.pop() || ''
      for (const event of events) {
        for (const line of event.split('\n').filter(line => line.startsWith('data:'))) {
          const payload = JSON.parse(line.slice(5).trim())
          if (payload.type === 'error') throw new Error(payload.message || '回复未完成')
          if (payload.mode) serviceMode.value = payload.mode
          if (Array.isArray(payload.sources)) updateMessage(placeholderId, target => { target.sources = payload.sources })
          if (payload.type === 'chunk') {
            fullText += payload.content || ''
            updateMessage(placeholderId, target => { target.text = fullText || '正在生成回复…'; target.received = !!fullText })
          }
          if (payload.type === 'done') { complete = true; sessionId.value = payload.session_id || sessionId.value }
        }
      }
      if (done) break
    }
    if (!complete || !fullText.trim()) throw new Error('连接提前结束，回复未完整生成，请重试')
    updateMessage(placeholderId, target => { target.text = fullText; target.incomplete = false })
    return fullText
  } finally {
    if (reader) { await reader.cancel().catch(() => null); reader.releaseLock() }
    if (streamController === controller) { streamController = null; isStreaming.value = false }
  }
}

const sendMessage = async () => {
  if (isSending.value) return
  if (!['offline', 'local', 'api'].includes(serviceMode.value)) { ElMessage.warning('服务模式尚未确认，请刷新后重试'); return }
  const text = inputMessage.value.trim()
  if (!text) {
    ElMessage.warning('先输入你的问题或需求。')
    return
  }

  if (!currentProject.value) teachingElements.value = null
  createMessage('user', text)
  conversationHistory.value.push({ role: 'user', content: text })
  const metricsNow = readUserMetrics()
  updateUserMetrics({ dialogues: Number(metricsNow.dialogues || 0) + 1 })
  inputMessage.value = ''
  isSending.value = true

  let placeholder = null
  try {
    const { wantsPpt, wantsLesson, wantsRevise } = detectIntent(text)

    if (wantsRevise && lastCoursewareId.value) {
      await revisePPT(text)
      return
    }

    if (wantsPpt) {
      await generatePPT(text)
      return
    }

    if (wantsLesson) {
      await generateLessonDoc(text)
      return
    }

    placeholder = createMessage('ai', '正在生成回复...')
    placeholder.incomplete = true
    const aiResponse = await streamChat(placeholder.id)
    conversationHistory.value.push({ role: 'assistant', content: aiResponse })
    // Extract teaching elements only for an explicit generation action, saving free API quota.
  } catch (error) {
    if (placeholder) markInterrupted(placeholder.id, error)
    else ElMessage.error(error.message || '发送失败')
  } finally {
    isSending.value = false
  }
}

const generatePPT = async instruction => {
  if (!['offline', 'local', 'api'].includes(serviceMode.value)) { ElMessage.warning('请等待服务模式确认'); return }
  isGeneratingPpt.value = true
  const placeholder = createMessage('ai', '正在生成 PPT，请稍候...')

  try {
    const fusionBundle = await buildFusionPayload()
    const response = await axios.post(`${API_BASE}/ppt/generate`, {
      instruction,
      content: instruction,
      conversation_history: conversationHistory.value,
      teaching_elements: teachingElements.value,
      fusion_result: fusionBundle?.instruction_set || null,
      generation_meta: {
        ...(fusionBundle?.generation_meta || {}),
        session_id: sessionId.value || '',
        source: 'ai-dialogue'
      }
    }, {
      headers: getAuthHeaders(),
      timeout: 180000
    })

    if (response.data.code !== 0 || !response.data.data?.courseware_id) {
      throw new Error(response.data.detail || response.data.message || 'PPT 生成失败')
    }

    lastCoursewareId.value = response.data.data.courseware_id
    await saveProjectArtifact(lastCoursewareId.value)
    window.localStorage.setItem(LAST_COURSEWARE_KEY, lastCoursewareId.value)
    window.localStorage.setItem(SIMULATE_COURSEWARE_KEY, lastCoursewareId.value)
    await fetchCoursewarePreview(lastCoursewareId.value, 'ppt').catch(() => null)
    const metricsNow = JSON.parse(window.localStorage.getItem(USER_METRICS_KEY) || '{"lesson_plans":0}')
    updateUserMetrics({ lesson_plans: Number(metricsNow.lesson_plans || 0) + 1 })
    const encodedId = encodeURIComponent(lastCoursewareId.value)
    updateMessage(placeholder.id, target => {
      target.text = `${previewData.value?.generation_meta?.is_template !== false ? '教学模板草稿已生成，请核对内容。' : 'PPT 草稿已生成，请核对内容。'}点击「全屏预览」查看、编辑页面与恢复版本。`
      target.attachments = [
        { name: '预览 PPT', action: 'preview', previewKind: 'ppt', coursewareId: lastCoursewareId.value, type: 'ppt' },
        { name: '进入模拟课堂', action: 'simulate', coursewareId: lastCoursewareId.value, type: 'file' },
        { name: '下载 PPT', url: withAuthQuery(`${API_BASE}/ppt/download/${encodedId}`), type: 'ppt' },
        { name: '导出整包', url: withAuthQuery(`${API_BASE}/courseware/export/${encodedId}`), type: 'file' }
      ]
    })
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || 'PPT 生成失败'
    updateMessage(placeholder.id, target => {
      target.text = `PPT 生成失败：${detail}`
    })
    ElMessage.error(detail)
  } finally {
    isGeneratingPpt.value = false
  }
}

const generateLessonDoc = async instruction => {
  if (!['offline', 'local', 'api'].includes(serviceMode.value)) { ElMessage.warning('请等待服务模式确认'); return }
  isGeneratingLesson.value = true
  const placeholder = createMessage('ai', '正在生成教案，请稍候...')

  try {
    const fusionBundle = lastFusionData.value || await buildFusionPayload().catch(() => null)
    const response = await axios.post(`${API_BASE}/lessonplan/generate`, {
      instruction,
      content: instruction,
      courseware_id: lastCoursewareId.value || undefined,
      title: fusionBundle?.instruction_set?.courseware_title,
      lesson_plan_data: fusionBundle?.instruction_set?.lesson_plan || null,
      generation_meta: {
        ...(fusionBundle?.generation_meta || {}),
        session_id: sessionId.value || '',
        source: 'ai-dialogue'
      }
    }, {
      headers: getAuthHeaders(),
      timeout: 180000
    })

    if (response.data.code !== 0 || !response.data.data?.courseware_id) {
      throw new Error(response.data.detail || response.data.message || '教案生成失败')
    }

    lastCoursewareId.value = response.data.data.courseware_id
    await saveProjectArtifact(lastCoursewareId.value)
    window.localStorage.setItem(LAST_COURSEWARE_KEY, lastCoursewareId.value)
    await fetchCoursewarePreview(lastCoursewareId.value, 'lesson').catch(() => null)
    const encodedId = encodeURIComponent(lastCoursewareId.value)
    updateMessage(placeholder.id, target => {
      target.text = '教案已生成完成，点击全屏预览查看教学过程和结构。'
      target.attachments = [
        { name: '预览教案', action: 'preview', previewKind: 'lesson', coursewareId: lastCoursewareId.value, type: 'doc' },
        { name: '下载教案 .docx', url: withAuthQuery(`${API_BASE}/lessonplan/download/${encodedId}`), type: 'doc' },
        { name: '导出整包', url: withAuthQuery(`${API_BASE}/courseware/export/${encodedId}`), type: 'file' }
      ]
    })
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || '教案生成失败'
    updateMessage(placeholder.id, target => {
      target.text = `教案生成失败：${detail}`
    })
    ElMessage.error(detail)
  } finally {
    isGeneratingLesson.value = false
  }
}

const generateInteractiveForCurrent = async (contentType = 'quiz') => {
  if (contentType !== 'quiz') {
    ElMessage.warning('动画生成功能已下线，当前仅支持互动习题。')
    return
  }
  if (!lastCoursewareId.value) {
    ElMessage.warning('请先生成 PPT，再添加互动习题。')
    return
  }

  const topic = inputMessage.value.trim() || previewData.value?.title || conversationHistory.value.at(-1)?.content || '课堂互动'
  const loadingRef = isGeneratingGame
  loadingRef.value = true
  const placeholder = createMessage('ai', '正在生成互动习题并挂载到当前课件...')

  try {
    const response = await axios.post(`${API_BASE}/interactive/ppt-content`, {
      topic,
      content_type: contentType,
      courseware_id: lastCoursewareId.value,
      slide_title: ''
    }, {
      headers: getAuthHeaders(),
      timeout: 120000
    })

    if (response.data.code !== 0) {
      throw new Error(response.data.detail || response.data.message || '互动内容生成失败')
    }

    await fetchCoursewarePreview(lastCoursewareId.value, 'ppt').catch(() => null)
    const htmlItem = response.data.data?.formats?.html5
    // 互动习题URL是相对路径 /interactive/xxx.html，需要拼接完整URL
    const gameUrl = htmlItem?.url ? publicUrl(htmlItem.url) : null
    updateMessage(placeholder.id, target => {
      target.text = '互动习题已生成并加入当前课件，右侧预览可直接打开。'
      target.attachments = [
        ...(gameUrl ? [{ name: '预览互动内容', url: gameUrl, type: 'file' }] : []),
        { name: '导出整包', url: withAuthQuery(`${API_BASE}/courseware/export/${encodeURIComponent(lastCoursewareId.value)}`), type: 'file' }
      ]
    })
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || '互动内容生成失败'
    updateMessage(placeholder.id, target => {
      target.text = `互动内容生成失败：${detail}`
    })
    ElMessage.error(detail)
  } finally {
    loadingRef.value = false
  }
}

const revisePPT = async feedback => {
  if (serviceMode.value === 'offline') {
    if (!previewData.value && lastCoursewareId.value) previewData.value = (await axios.get(`${API_BASE}/courseware/preview/${encodeURIComponent(lastCoursewareId.value)}`)).data.data
    previewFullscreenVisible.value = true
    createMessage('ai', '离线模式请在预览中选择页码，点击「编辑这一页」。保存会保留历史版本，不会自动猜测并覆盖页面。')
    return
  }
  if (!lastCoursewareId.value) {
    ElMessage.warning('还没有可修改的课件，请先生成一次 PPT。')
    return
  }

  const placeholder = createMessage('ai', '正在根据你的修改意见重新生成 PPT...')

  try {
    const response = await axios.post(`${API_BASE}/ppt/revise`, {
      courseware_id: lastCoursewareId.value,
      feedback,
      expected_revision: previewData.value?.edit_revision || 0
    }, {
      headers: getAuthHeaders(),
      timeout: 180000
    })

    if (response.data.code !== 0 || !response.data.data?.courseware_id) {
      throw new Error(response.data.detail || response.data.message || 'PPT 修改失败')
    }

    lastCoursewareId.value = response.data.data.courseware_id
    await saveProjectArtifact(lastCoursewareId.value)
    window.localStorage.setItem(LAST_COURSEWARE_KEY, lastCoursewareId.value)
    window.localStorage.setItem(SIMULATE_COURSEWARE_KEY, lastCoursewareId.value)
    await fetchCoursewarePreview(lastCoursewareId.value, 'ppt').catch(() => null)
    const encodedId = encodeURIComponent(lastCoursewareId.value)
    updateMessage(placeholder.id, target => {
      target.text = '已根据你的意见完成更新，右侧预览也已经同步刷新。'
      target.attachments = [
        { name: '预览新版 PPT', action: 'preview', previewKind: 'ppt', coursewareId: lastCoursewareId.value, type: 'ppt' },
        { name: '下载新版 PPT', url: withAuthQuery(`${API_BASE}/ppt/download/${encodedId}`), type: 'ppt' },
        { name: '导出整包', url: withAuthQuery(`${API_BASE}/courseware/export/${encodedId}`), type: 'file' }
      ]
    })
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || 'PPT 修改失败'
    updateMessage(placeholder.id, target => {
      target.text = `PPT 修改失败：${detail}`
    })
    ElMessage.error(detail)
  }
}

const uploadAndParse = async (rawFile, label) => {
  if (!rawFile) return

  const loading = ElLoading.service({ lock: true, text: `正在上传并解析${label}...` })
  try {
    const formData = new FormData()
    formData.append('file', rawFile)
    const response = await axios.post(`${API_BASE}/file/parse`, formData, {
      headers: { 'Content-Type': 'multipart/form-data', ...getAuthHeaders() },
      timeout: 120000
    })

    if (response.data.code !== 0 || !response.data.data) {
      throw new Error(response.data.detail || response.data.message || '资料解析失败')
    }

    const item = {
      asset_id: response.data.data.asset_id,
      name: response.data.data.filename || rawFile.name,
      content: [response.data.data.content, response.data.data.hint].filter(Boolean).join('\n') || '未提取到文本内容'
    }
    parsedRefs.value.push(item)
    const metricsNow = JSON.parse(window.localStorage.getItem(USER_METRICS_KEY) || '{"knowledge":0}')
    updateUserMetrics({ knowledge: Number(metricsNow.knowledge || 0) + 1 })
    ElMessage.success(`${label} 上传并解析成功`)
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || '资料解析失败'
    ElMessage.error(detail)
  } finally {
    loading.close()
  }
}

const stopVoiceInput = () => {
  if (voiceRecognition) {
    try {
      voiceRecognition.stop()
    } catch {
      // SpeechRecognition may already be stopped by the browser.
    }
  }
  voiceRecognition = null
  isVoiceRecording.value = false
  voiceStatusText.value = '正在监听，请开始说话'
}

const startVoiceInput = async () => {
  if (isVoiceRecording.value) {
    stopVoiceInput()
    return
  }

  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition
  if (!Recognition) {
    ElMessage.warning('当前浏览器暂不支持语音识别，请使用 Chrome 或 Edge，或直接输入文字。')
    return
  }

  if (!window.isSecureContext && window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1') {
    ElMessage.warning('语音识别需要 HTTPS 或 localhost 环境，请直接输入文字。')
    return
  }

  try {
    await ElMessageBox.confirm('浏览器语音识别可能将音频发送给浏览器供应商。私密内容请直接输入文字。是否启用本次语音输入？', '语音隐私提示', { confirmButtonText: '启用', cancelButtonText: '取消', type: 'info' })
  } catch { return }
  const recognition = new Recognition()
  voiceRecognition = recognition
  recognition.lang = 'zh-CN'
  recognition.interimResults = true
  recognition.continuous = true
  recognition.maxAlternatives = 1
  voiceStatusText.value = '正在监听，请开始说话；再次点击可停止。'
  isVoiceRecording.value = true

  recognition.onresult = event => {
    const transcript = Array.from(event.results || [])
      .map(result => result?.[0]?.transcript || '')
      .join('')
      .replace(/\s+/g, ' ')
      .trim()
    if (transcript) {
      inputMessage.value = transcript
      const latest = event.results?.[event.results.length - 1]
      voiceStatusText.value = latest?.isFinal ? '识别完成，已填入输入框。' : `正在识别：${transcript}`
    }
  }

  recognition.onerror = event => {
    const errorMap = {
      'not-allowed': '麦克风权限被拒绝，请在浏览器地址栏允许麦克风权限。',
      'service-not-allowed': '浏览器语音服务不可用，请检查浏览器设置或改用文字输入。',
      'no-speech': '没有检测到语音，请靠近麦克风再试一次。',
      'audio-capture': '没有检测到可用麦克风。',
      network: '语音识别网络服务不可用，请稍后再试。',
      aborted: '语音识别已停止。'
    }
    if (event.error !== 'aborted') {
      ElMessage.error(errorMap[event.error] || `语音识别失败：${event.error || '未知错误'}`)
    }
  }

  recognition.onend = () => {
    isVoiceRecording.value = false
    voiceRecognition = null
    voiceStatusText.value = '正在监听，请开始说话'
  }

  try {
    recognition.start()
  } catch (error) {
    isVoiceRecording.value = false
    voiceRecognition = null
    ElMessage.error(error?.message || '语音识别启动失败，请稍后再试。')
  }
}

const copyMessage = async text => {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败')
  }
}

const messageToHistory = (message) => {
  if (!message?.text || message.incomplete) return null
  if (message.sender === 'user') return { role: 'user', content: message.text }
  if (message.sender === 'ai') return { role: 'assistant', content: message.text }
  return null
}

const regenerateMessage = async message => {
  if (isSending.value) return
  const aiIndex = messages.value.findIndex(item => item.id === message.id)
  if (aiIndex < 0) return
  const previousUserIndex = [...messages.value.slice(0, aiIndex)].reverse().findIndex(item => item.sender === 'user')
  if (previousUserIndex < 0) {
    ElMessage.warning('这条回复前面没有可重试的问题。')
    return
  }

  const actualUserIndex = aiIndex - previousUserIndex - 1
  const historyForRetry = messages.value
    .slice(0, aiIndex)
    .map(messageToHistory)
    .filter(Boolean)

  if (!historyForRetry.length || historyForRetry.at(-1)?.role !== 'user') {
    const userMessage = messages.value[actualUserIndex]
    historyForRetry.push({ role: 'user', content: userMessage.text })
  }

  messages.value = messages.value.slice(0, aiIndex + 1)
  updateMessage(message.id, target => {
    target.text = '正在重新生成回复...'
    target.attachments = []
    target.sources = []
    target.received = false
    target.incomplete = true
  })

  isSending.value = true
  try {
    const aiResponse = await streamChat(message.id, historyForRetry)
    conversationHistory.value = [...historyForRetry, { role: 'assistant', content: aiResponse }]
    if (!currentProject.value) teachingElements.value = null
  } catch (error) {
    markInterrupted(message.id, error)
  } finally {
    isSending.value = false
  }
}

const generatePptFromCurrent = async () => {
  const text = inputMessage.value.trim() || conversationHistory.value.at(-1)?.content
  if (!text) {
    ElMessage.warning('先输入当前要生成的课件需求。')
    return
  }
  await generatePPT(text)
}

const generateLessonDocFromCurrent = async () => {
  const text = inputMessage.value.trim() || conversationHistory.value.at(-1)?.content
  if (!text) {
    ElMessage.warning('先输入当前要生成的教案需求。')
    return
  }
  await generateLessonDoc(text)
}

watch(
  [
    messages,
    conversationHistory,
    sessionId,
    lastCoursewareId,
    lastFusionData,
    teachingElements,
    parsedRefs,
    previewData,
    previewMode,
    inputMessage
  ],
  () => {
    persistChatState()
  },
  { deep: true }
)

onMounted(async () => {
  try {
  try {
    const response = await fetch('/health')
    if (response.ok) { const info = await response.json(); serviceMode.value = info.mode || 'offline'; serviceProfile.value = info.api_profile || 'legacy'; spaceLabel.value = info.space_label || '' }
  } catch { /* Offline is the safe default until the backend responds. */ }
  if (route.query.project) {
    try {
      const response = await axios.get(`${API_BASE}/projects/${encodeURIComponent(route.query.project)}`)
      currentProject.value = response.data.data
      selectedKnowledgeIds.value = currentProject.value.knowledge_ids
      teachingElements.value = { ...currentProject.value }
      inputMessage.value = `请为「${currentProject.value.topic}」备课，授课对象：${currentProject.value.target_audience || '待补充'}，时长：${currentProject.value.course_duration || '待补充'}。`
      if (currentProject.value.current_courseware_id) {
        lastCoursewareId.value = currentProject.value.current_courseware_id
        // Text preview is immediately available without requiring Office.
        previewData.value = (await axios.get(`${API_BASE}/courseware/preview/${encodeURIComponent(lastCoursewareId.value)}`)).data.data
      }
      if (currentProject.value.sources_changed) ElMessage.warning('备课参考资料已变化，请重新核对')
    } catch { ElMessage.error('备课任务读取失败，请返回工作台重试'); return }
  }
  const saved = window.sessionStorage.getItem(CHAT_STORAGE_KEY)
  if (saved) {
    try {
      const parsed = JSON.parse(saved)
      messages.value = Array.isArray(parsed.messages) && parsed.messages.length ? parsed.messages : createInitialMessages()
      messages.value.forEach(message => { if (message.incomplete && !message.text?.includes('上次回复未完成')) message.text = message.received ? message.text + '\n\n上次回复未完成，可重新生成。' : '上次回复未完成，可重新生成。' })
      conversationHistory.value = Array.isArray(parsed.conversationHistory) ? parsed.conversationHistory : []
      sessionId.value = parsed.sessionId || ''
      if (!currentProject.value) lastCoursewareId.value = parsed.lastCoursewareId || ''
      lastFusionData.value = parsed.lastFusionData || null
      if (!currentProject.value) teachingElements.value = parsed.teachingElements || null
      parsedRefs.value = Array.isArray(parsed.parsedRefs) ? parsed.parsedRefs : []
      if (!currentProject.value) selectedKnowledgeIds.value = Array.isArray(parsed.selectedKnowledgeIds) ? parsed.selectedKnowledgeIds : null
      if (!currentProject.value) previewData.value = parsed.previewData || null
      previewMode.value = parsed.previewMode || 'ppt'
      previewImageStatus.value = parsed.previewImageStatus || 'idle'
      previewImageMessage.value = parsed.previewImageMessage || ''
      if (previewImageStatus.value === 'loading') {
        refreshPptImages(previewData.value?.courseware_id, ++previewVersion)
      }
      inputMessage.value = parsed.inputMessage || inputMessage.value
      messageSeed.value = Number(parsed.messageSeed) || (messages.value.length + 1)
    } catch {
      messages.value = createInitialMessages()
    }
  }

  // 检查是否有从模拟课堂页面传递过来的修改意见
  const pendingFeedback = window.localStorage.getItem(PENDING_FEEDBACK_KEY)
  const pendingCoursewareId = window.localStorage.getItem(PENDING_COURSEWARE_KEY)
  if (pendingFeedback && pendingCoursewareId) {
    // 清除pending状态
    window.localStorage.removeItem(PENDING_FEEDBACK_KEY)
    window.localStorage.removeItem(PENDING_COURSEWARE_KEY)
    // 设置课件ID
    lastCoursewareId.value = pendingCoursewareId
    window.localStorage.setItem(LAST_COURSEWARE_KEY, pendingCoursewareId)
    // 添加系统消息说明来源
    createMessage('ai', `收到来自模拟课堂的修改意见：${pendingFeedback}\n\n正在根据该意见修改PPT...`)
    // 自动执行修改
    setTimeout(() => {
      revisePPT(pendingFeedback)
    }, 500)
  }

  if (route.query.preview) await openSavedCourseware(String(route.query.preview))
  await scrollToBottom()
  } finally { finishInitialization() }
})

onUnmounted(() => {
  viewDisposed = true
  previewVersion++
  stopGeneration()
  finishInitialization()
  stopVoiceInput()
})
</script>

<style scoped src="../styles/chat.css"></style>
