<template>
  <div class="simulate-class-page workspace-page">
    <div class="page-intro">
      <div class="header-intro">
        <h1>把备课带进课堂</h1>
        <p>选择课件，演练提问与回应，再把课堂反馈带回备课。</p>
      </div>
      <div class="header-actions">
        <el-button @click="goToDialogue">返回备课对话</el-button>
      </div>
    </div>

    <div class="classroom-config">
      <div class="config-field course-field"><label>演练课件</label><el-select v-model="coursewareId" :disabled="classroomBusy" :loading="isLoadingPreview" clearable filterable placeholder="选择已生成的课件" aria-label="演练课件" @change="value => value ? loadCourseware() : resetClassroomState()"><el-option v-for="item in coursewareOptions" :key="item.courseware_id" :label="item.title" :value="item.courseware_id" /></el-select></div>
      <div class="config-field"><label>你的角色</label><el-select v-model="role" aria-label="你的角色">
        <el-option label="我是老师（演练教学）" value="teacher" />
        <el-option label="我是学生（先实验再模拟）" value="student" />
      </el-select></div>
      <div class="config-field"><label>课堂场景</label><el-select v-model="scenario" :disabled="classroomBusy" placeholder="选择模拟场景" aria-label="课堂场景">
        <el-option label="概念讲解型课堂" value="concept" />
        <el-option label="实验探究型课堂" value="experiment" />
        <el-option label="案例讨论型课堂" value="case_discussion" />
        <el-option label="复习巩固型课堂" value="review" />
      </el-select></div>
      <el-button type="primary" :loading="isSimulating" :disabled="!previewData || isLoadingPreview || classroomBusy" @click="startSimulation">开始模拟课堂</el-button>
    </div>

    <div class="main-grid">
      <!-- 左侧：AI数字人 + 教学案例分析（占2份） -->
      <section class="panel left-panel">
        <div v-if="!previewData" class="quiet-empty classroom-empty"><el-icon><Monitor /></el-icon><h3>先准备一份课件</h3><p>在上方选择已有课件，或到对话中生成新的课程草稿。</p><el-button @click="goToDialogue">去对话备课</el-button></div>
        <!-- AI数字人区域 -->
        <div v-if="previewData" class="digital-human-section">
          <div class="panel-title">课堂场景 <span class="scene-label">场景示意</span></div>
          <div class="scene-stage">
            <div class="scene-photo"></div>
            <div class="scene-overlay-info">
              <div class="scene-title">{{ previewData?.title || '尚未加载课件' }}</div>
              <div class="scene-sub">场景：{{ scenarioLabel }}</div>
            </div>

            <!-- 对话气泡 -->
            <div class="bubble-layer">
              <div v-for="(bubble, idx) in sceneBubbles" :key="`bubble-${idx}`" class="qa-bubble" :class="bubble.type" :style="{ left: bubble.left, top: bubble.top }">
                <div class="bubble-role">{{ bubble.name }}</div>
                <div class="bubble-text">{{ bubble.previewText }}</div>
              </div>
            </div>
          </div>
        </div>

        <!-- 课件预览区域 - 带缩略图预览 -->
        <div v-if="previewData" class="preview-section-panel">
          <div class="panel-title">
            课件预览
            <el-button v-if="previewData" text size="small" @click="showPreviewDetail = true">查看详情</el-button>
          </div>
          <div v-if="!previewData" class="empty-block">
            <p>请先在 AI 对话中生成 PPT，模拟课堂会自动接收课件并显示预览。</p>
            <p>开启新对话后，这里的课件和课堂记录会同步清空。</p>
          </div>
          <div v-else class="simple-preview">
            <div class="preview-header-simple">
              <div class="preview-title-simple">{{ previewData.title || '未命名课件' }}</div>
              <el-tag size="small" type="info">{{ slideCount }} 页</el-tag>
            </div>
            <p v-if="previewImageMessage" class="empty-text" role="status">{{ previewImageMessage }}</p>

            <div class="ppt-main-preview">
              <img
                v-if="currentPreviewImage"
                :src="currentPreviewImage"
                :alt="`第${selectedSlideIndex + 1}页预览`"
                class="ppt-main-image"
              />
              <div v-else class="ppt-slide-fallback">
                <div class="fallback-slide-title">{{ currentSlide?.title || '未命名页面' }}</div>
                <ul>
                  <li v-for="(content, cidx) in (currentSlide?.content || []).slice(0, 5)" :key="cidx">{{ content }}</li>
                </ul>
                <div v-if="!(currentSlide?.content || []).length" class="empty-text">当前页暂无摘要内容</div>
              </div>
            </div>

            <div v-if="thumbnailItems.length" class="preview-thumbnails">
              <div 
                v-for="item in thumbnailItems" 
                :key="item.index"
                class="thumbnail-item"
                :class="{ 'has-question': questionLookup[item.index], 'active': selectedSlideIndex === item.index }"
                @click="selectedSlideIndex = item.index"
              >
                <img v-if="item.image" :src="item.image" :alt="`第${item.index + 1}页`" />
                <div v-else class="thumbnail-fallback">{{ item.index + 1 }}</div>
                <span class="thumbnail-num">{{ item.index + 1 }}</span>
                <el-icon v-if="questionLookup[item.index]" class="thumbnail-question-icon"><ChatDotRound /></el-icon>
              </div>
            </div>

            <div v-if="currentSlide" class="selected-slide-detail">
              <div class="selected-slide-header">
                <span class="selected-slide-num">第 {{ selectedSlideIndex + 1 }} 页</span>
                <span class="selected-slide-title">{{ currentSlide.title || '未命名' }}</span>
              </div>
              <div class="selected-slide-content">
                <p v-for="(content, cidx) in (currentSlide.content || []).slice(0, 5)" :key="cidx">{{ content }}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- 教学案例分析区域 -->
        <div v-if="previewData" class="case-section-panel">
          <div class="panel-title">教学案例分析</div>
          <div v-if="previewData?.lesson_plan" class="lesson-plan-preview">
            <div class="case-label">教案预览</div>
            <div class="lesson-process-list">
              <div v-for="(step, idx) in (previewData.lesson_plan.teaching_process || []).slice(0, 4)" :key="`lesson-${idx}`" class="lesson-process-item">
                <strong>{{ step.step || `环节 ${idx + 1}` }}</strong>
                <span>{{ step.duration || '时长待定' }}</span>
                <p>{{ step.content || '暂无内容' }}</p>
              </div>
            </div>
            <el-button size="small" type="primary" plain @click="downloadLessonPlan">下载教案 Word</el-button>
          </div>
          <div v-if="!caseAnalysis" class="empty-block">
            <p>点击"生成教学案例分析"后，系统将分析课堂互动记录并生成Word文档。</p>
            <p>内容包含：问题描述、成因分析、干预方案、互动记录、教学反思等。</p>
          </div>
          <div v-else class="case-content">
            <h4>{{ caseAnalysis.case_title }}</h4>
            <p class="case-meta"><strong>角色：</strong>{{ caseAnalysis.role }} ｜ <strong>场景：</strong>{{ caseAnalysis.scenario }}</p>
            <div class="case-item">
              <div class="case-label">教学目标</div>
              <ul><li v-for="(item, idx) in caseAnalysis.teaching_objectives || []" :key="`obj-${idx}`">{{ item }}</li></ul>
            </div>
            <div class="case-item">
              <div class="case-label">问题与成因</div>
              <ul><li v-for="(item, idx) in (caseAnalysis.problem_description || []).slice(0, 3)" :key="`p-${idx}`">{{ item }}</li></ul>
            </div>
            <div class="case-item">
              <div class="case-label">教学反思</div>
              <ul><li v-for="(item, idx) in (caseAnalysis.teaching_reflection_and_optimization || []).slice(0, 3)" :key="`r-${idx}`">{{ item }}</li></ul>
            </div>
            <div class="case-actions">
              <el-button type="primary" size="small" @click="downloadCaseDoc">下载 Word</el-button>
              <el-button size="small" @click="goToDialogue">优化课件</el-button>
            </div>
          </div>
        </div>

        <!-- 预览详情弹窗 -->
        <el-dialog
          v-model="showPreviewDetail"
          title="课件详情"
          width="700px"
          destroy-on-close
        >
          <div v-if="previewData" class="preview-dialog-content">
            <h3>{{ previewData.title || '未命名课件' }}</h3>
            <div class="preview-slides-detail">
              <div 
                v-for="(slide, idx) in previewData.ppt_outline?.slides || []" 
                :key="idx"
                class="slide-detail-item"
              >
                <div class="slide-detail-header">
                  <span class="slide-detail-num">第 {{ idx + 1 }} 页</span>
                  <span class="slide-detail-title">{{ slide.title || '未命名' }}</span>
                  <el-tag v-if="questionLookup[idx]" size="small" type="warning" effect="plain">有提问</el-tag>
                </div>
                <div class="slide-detail-content">
                  <p v-for="(content, cidx) in (slide.content || []).slice(0, 3)" :key="cidx">{{ content }}</p>
                </div>
              </div>
            </div>
          </div>
        </el-dialog>
      </section>

      <!-- 右侧：教学互动记录（占1份） -->
      <section class="panel right-panel">
        <div class="panel-title">教学互动记录</div>
        <div v-if="classMessages.length === 0" class="empty-block">
          <p v-if="!previewData">选择课件并开始模拟后，课堂提问会出现在这里。</p>
          <p v-else>点击"开始模拟课堂"后，系统会生成数字人提问气泡并进入互动。</p>
          <p v-if="role === 'student'">学生角色建议先完成虚拟实验，再回来启动课堂模拟。</p>
        </div>
        <div v-else class="message-list">
          <div v-for="(message, index) in classMessages" :key="index" :class="['message-item', message.role === 'user' ? 'teacher' : 'student']">
            <div class="message-head">
              <strong>{{ senderName(message) }}</strong>
              <span v-if="message.turn">第 {{ message.turn }} 轮</span>
            </div>
            <div class="message-text">{{ message.text }}</div>
            <div v-if="message.suggestion" class="message-tip">教学建议：{{ message.suggestion }}</div>
            <div v-if="message.role !== 'user'" class="message-actions">
              <el-button text size="small" @click="fillReply(message)">引用回应</el-button>
              <el-button text size="small" type="primary" @click="pushToDialogue(message)">用于修改课件</el-button>
            </div>
          </div>
        </div>

        <div class="reply-box">
          <el-input
            v-model="teacherInput"
            type="textarea"
            :disabled="!previewData"
            resize="none"
            :autosize="{ minRows: 3, maxRows: 6 }"
            :placeholder="role === 'teacher' ? '输入教师回应，继续课堂互动。' : '输入学生追问或实验观察，继续课堂模拟。'"
          />
          <div class="reply-actions">
            <el-button :disabled="!previewData || !teacherInput.trim() || isLoadingPreview || classroomBusy" :loading="isFollowingUp" @click="sendTeacherMessage">发送并继续</el-button>
            <el-button type="success" :loading="isGeneratingCase" :disabled="!previewData || isLoadingPreview || classroomBusy" @click="generateCaseAnalysis">生成案例分析</el-button>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ChatDotRound, Monitor } from '@element-plus/icons-vue'
import axios from 'axios'
import { API_BASE, publicUrl } from '../config/api'
import { loadPptImages } from '../config/pptPreview'

const router = useRouter()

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
const EXPERIMENT_HISTORY_KEY = scopedKey('experimentHistory')
const SIMULATE_COURSEWARE_KEY = scopedKey('simulateCoursewareId')
const LAST_COURSEWARE_KEY = scopedKey('lastCoursewareId')
const PENDING_FEEDBACK_KEY = scopedKey('pendingFeedback')
const PENDING_COURSEWARE_KEY = scopedKey('pendingCoursewareId')

const coursewareId = ref('')
const coursewareOptions = ref([])
const role = ref('teacher')
const scenario = ref('concept')
const teacherInput = ref('')
const classMessages = ref([])
const previewData = ref(null)
const caseAnalysis = ref(null)
const isLoadingPreview = ref(false)
const previewImageMessage = ref('')
const isSimulating = ref(false)
const isFollowingUp = ref(false)
const isGeneratingCase = ref(false)
const classroomBusy = computed(() => isSimulating.value || isFollowingUp.value || isGeneratingCase.value)
let previewVersion = 0
const showPreviewDetail = ref(false)
const selectedSlideIndex = ref(0)
const previewImages = computed(() => previewData.value?.preview_image_urls || previewData.value?.preview_images || [])
const slides = computed(() => previewData.value?.ppt_outline?.slides || [])
const slideCount = computed(() => Math.max(slides.value.length, previewImages.value.length))
const currentSlide = computed(() => slides.value[selectedSlideIndex.value] || null)
const currentPreviewImage = computed(() => previewImages.value[selectedSlideIndex.value] || '')
const thumbnailItems = computed(() => {
  const count = slideCount.value
  return Array.from({ length: count }, (_, index) => ({
    index,
    image: previewImages.value[index] || '',
    title: slides.value[index]?.title || `第 ${index + 1} 页`,
  }))
})

// 计算属性：问题查找表
const questionLookup = computed(() => {
  const lookup = {}
  const markers = previewData.value?.simulate_class?.question_markers || []
  markers.forEach(marker => {
    lookup[marker.slide_index] = marker
  })
  return lookup
})

const scenarioMap = {
  concept: '概念讲解型课堂',
  experiment: '实验探究型课堂',
  case_discussion: '案例讨论型课堂',
  review: '复习巩固型课堂'
}

const scenarioLabel = computed(() => scenarioMap[scenario.value] || '常规课堂')
const caseDownloadUrl = computed(() => publicUrl(`${API_BASE}/case-analysis/download/${encodeURIComponent(coursewareId.value)}`))
const lessonPlanDownloadUrl = computed(() => publicUrl(`${API_BASE}/lessonplan/download/${encodeURIComponent(coursewareId.value)}`))

const senderName = message => {
  if (message.role === 'user') return role.value === 'teacher' ? '教师' : '学生'
  if (role.value === 'student') {
    if (message.sender === 'student_a') return '数字人导师'
    if (message.sender === 'student_b') return '学习同伴A'
    if (message.sender === 'student_c') return '学习同伴B'
  }
  if (message.sender === 'student_a') return '学生A'
  if (message.sender === 'student_b') return '学生B'
  if (message.sender === 'student_c') return '学生C'
  return '课堂角色'
}

// 轮流发言逻辑：固定场景图上只展示简化占位气泡
const sceneBubbles = computed(() => {
  const aiMessages = classMessages.value.filter(item => item.role !== 'user')
  const latestMessage = aiMessages[aiMessages.length - 1]
  if (!latestMessage) return []

  const bubblePositions = [
    { left: '8%', top: '48%' },
    { left: '24%', top: '42%' },
    { left: '42%', top: '48%' },
    { left: '66%', top: '44%' },
    { left: '82%', top: '48%' }
  ]
  const position = bubblePositions[(aiMessages.length - 1) % bubblePositions.length]

  return [{
    name: senderName(latestMessage),
    previewText: '……',
    type: latestMessage.sender?.includes('student') ? 'student-bubble' : 'teacher-bubble',
    left: position.left,
    top: position.top
  }]
})

const goToDialogue = () => router.push('/ai-dialogue')

const resetClassroomState = () => {
  previewVersion++
  isLoadingPreview.value = false
  coursewareId.value = ''
  teacherInput.value = ''
  classMessages.value = []
  previewData.value = null
  previewImageMessage.value = ''
  caseAnalysis.value = null
  selectedSlideIndex.value = 0
  window.localStorage.removeItem(SIMULATE_COURSEWARE_KEY)
}

const loadPptPreviewImages = async (id, version) => {
  if (!id || !previewData.value?.ppt_outline) return
  const isCurrent = () => version === previewVersion && id === coursewareId.value
  const images = await loadPptImages(id, isCurrent, (_, message) => { previewImageMessage.value = message })
  if (images && isCurrent()) previewData.value = { ...previewData.value, preview_image_urls: images }
}

const loadCourseware = async () => {
  if (!coursewareId.value) {
    ElMessage.warning('请先选择演练课件。')
    return
  }
  const id = coursewareId.value, version = ++previewVersion
  previewImageMessage.value = ''
  previewData.value = null; classMessages.value = []; caseAnalysis.value = null; teacherInput.value = ''
  isLoadingPreview.value = true
  try {
    const response = await axios.get(`${API_BASE}/courseware/preview/${encodeURIComponent(id)}`)
    if (response.data.code !== 0) {
      throw new Error(response.data.detail || response.data.message || '读取课件失败')
    }
    if (version !== previewVersion || id !== coursewareId.value) return
    previewData.value = response.data.data
    caseAnalysis.value = response.data.data.case_analysis || null
    classMessages.value = response.data.data.simulate_class?.messages || []
    selectedSlideIndex.value = 0
    loadPptPreviewImages(id, version)
    window.localStorage.setItem(LAST_COURSEWARE_KEY, coursewareId.value)
    window.localStorage.setItem(SIMULATE_COURSEWARE_KEY, coursewareId.value)
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || '读取课件失败'
    if (version === previewVersion) ElMessage.error(detail)
  } finally {
    if (version === previewVersion) isLoadingPreview.value = false
  }
}

const startSimulation = async () => {
  if (classroomBusy.value || isLoadingPreview.value || !previewData.value) return
  if (!coursewareId.value) {
    ElMessage.warning('请先读取课件。')
    return
  }
  isSimulating.value = true
  try {
    const experimentHistory = JSON.parse(window.localStorage.getItem(EXPERIMENT_HISTORY_KEY) || '[]')
    const experimentHint = role.value === 'student' && experimentHistory.length
      ? `学生最近完成实验：${experimentHistory.slice(0, 2).map(item => item.name).join('、')}`
      : ''

    const response = await axios.post(`${API_BASE}/simulate-class`, {
      courseware_id: coursewareId.value,
      duration: 45,
      teacher_message: experimentHint,
      role: role.value,
      scenario: scenarioLabel.value
    })
    if (response.data.code !== 0) {
      throw new Error(response.data.detail || response.data.message || '模拟课堂启动失败')
    }
    classMessages.value = response.data.data.messages || []
    previewData.value = {
      ...(previewData.value || {}),
      simulate_class: response.data.data
    }
    ElMessage.success('模拟课堂已启动。')
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || '模拟课堂启动失败'
    ElMessage.error(detail)
  } finally {
    isSimulating.value = false
  }
}

const sendTeacherMessage = async () => {
  if (classroomBusy.value || isLoadingPreview.value || !previewData.value) return
  const text = teacherInput.value.trim()
  if (!text) {
    ElMessage.warning('请输入课堂回应内容。')
    return
  }
  if (!coursewareId.value) {
    ElMessage.warning('缺少课件 ID。')
    return
  }
  isFollowingUp.value = true
  try {
    const response = await axios.post(`${API_BASE}/simulate-class/follow-up`, {
      courseware_id: coursewareId.value,
      teacher_message: text,
      duration: 45,
      role: role.value
    })
    if (response.data.code !== 0) {
      throw new Error(response.data.detail || response.data.message || '继续模拟失败')
    }
    classMessages.value = response.data.data.messages || []
    previewData.value = {
      ...(previewData.value || {}),
      simulate_class: response.data.data
    }
    teacherInput.value = ''
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || '继续模拟失败'
    ElMessage.error(detail)
  } finally {
    isFollowingUp.value = false
  }
}

const fillReply = message => {
  teacherInput.value = `针对${senderName(message)}提出的"${message.text}"，我的教学回应是：`
}

const pushToDialogue = message => {
  const feedback = message.suggestion || message.text || ''
  if (!feedback || !coursewareId.value) {
    ElMessage.warning('该条消息暂无可用反馈。')
    return
  }
  window.localStorage.setItem(PENDING_FEEDBACK_KEY, feedback)
  window.localStorage.setItem(PENDING_COURSEWARE_KEY, coursewareId.value)
  window.localStorage.setItem(LAST_COURSEWARE_KEY, coursewareId.value)
  router.push('/ai-dialogue')
}

const generateCaseAnalysis = async () => {
  if (classroomBusy.value || isLoadingPreview.value || !previewData.value) return
  if (!coursewareId.value) {
    ElMessage.warning('请先读取课件。')
    return
  }
  isGeneratingCase.value = true
  try {
    const response = await axios.post(`${API_BASE}/case-analysis/generate`, {
      courseware_id: coursewareId.value,
      role: role.value,
      scenario: scenarioLabel.value
    })
    if (response.data.code !== 0) {
      throw new Error(response.data.detail || response.data.message || '案例分析生成失败')
    }
    caseAnalysis.value = response.data.data.structure || null
    ElMessage.success('教学案例分析已生成，可下载 Word 文档。')
  } catch (error) {
    const detail = error.response?.data?.detail || error.message || '案例分析生成失败'
    ElMessage.error(detail)
  } finally {
    isGeneratingCase.value = false
  }
}

const downloadCaseDoc = () => {
  if (!coursewareId.value) return
  window.open(caseDownloadUrl.value, '_blank')
}

const downloadLessonPlan = () => {
  if (!coursewareId.value) return
  window.open(lessonPlanDownloadUrl.value, '_blank')
}

onUnmounted(() => { previewVersion++ })

onMounted(async () => {
  try { coursewareOptions.value = ((await axios.get(`${API_BASE}/courseware`)).data.data || []).filter(item => item.status === 'ready') }
  catch { ElMessage.warning('课件列表未读取，请刷新页面重试') }
  const savedId = window.localStorage.getItem(SIMULATE_COURSEWARE_KEY) || ''
  coursewareId.value = coursewareOptions.value.some(item => item.courseware_id === savedId) ? savedId : ''
  if (coursewareId.value) {
    await loadCourseware()
  } else {
    resetClassroomState()
  }
})
</script>

<style scoped src="../styles/classroom.css"></style>
