<template>
  <div class="workbench" :class="{ 'fullscreen': isFullscreen }">
    <div class="workbench-header">
      <div v-if="showModeSwitch" class="workbench-head">
        <div class="workbench-title">{{ title }}</div>
        <el-segmented
          :model-value="mode"
          :options="modeOptions"
          size="small"
          :disabled="!previewData"
          @update:model-value="value => emit('update:mode', value)"
        />
      </div>
      <div class="header-actions">
        <el-button 
          v-if="previewData" 
          text 
          size="small" 
          @click="toggleFullscreen"
          class="fullscreen-btn"
        >
          <el-icon><component :is="isFullscreen ? Close : FullScreen" /></el-icon>
          {{ isFullscreen ? '退出全屏' : '全屏预览' }}
        </el-button>
      </div>
    </div>

    <div v-if="!previewData" class="empty-text">{{ emptyText }}</div>

    <div v-else class="workbench-body">
      <div class="preview-meta">
        <div class="preview-title">{{ previewData.title || '未命名内容' }}</div>
        <div class="preview-subtitle">版本 {{ previewData.edit_revision || 0 }} · {{ previewData.generation_meta?.is_template !== false ? '含教学模板，请核对内容' : '模型草稿，请核对内容' }}</div>
        <p v-if="previewData.generation_meta?.fallback_reason" class="preview-note">{{ previewData.generation_meta.fallback_reason }}</p>
        <details><summary>课件详细信息</summary><span>编号：{{ previewData.courseware_id }}</span></details>
      </div>

      <div v-if="activeMode === 'ppt' && previewData.ppt_outline" class="preview-section">
        <div v-if="imageStatus === 'loading'" class="preview-note" role="status">{{ imageMessage || '正在生成图片预览…' }}</div>
        <div v-else-if="imageStatus === 'fallback' && imageMessage" class="preview-note muted">{{ imageMessage }}</div>

        <div v-if="questionMarkers.length" class="question-summary">
          <div class="section-heading">学生提问页码</div>
          <div class="question-badge-list">
            <span v-for="marker in questionMarkers" :key="marker.slide_index" class="question-badge">
              第 {{ marker.slide_index + 1 }} 页
            </span>
          </div>
          <div class="empty-text">这些高亮仅用于预览，不会出现在下载后的 PPT 中。</div>
        </div>

        <div class="preview-stage" :class="{ 'fullscreen-stage': isFullscreen }">
          <div class="slide-selector">
            <button
              v-for="(slide, index) in slides"
              :key="`${slide.title}-${index}`"
              type="button"
              :class="['slide-chip', { active: selectedSlideIndex === index, flagged: !!questionLookup[index] }]"
              @click="selectedSlideIndex = index"
            >
              <span>第 {{ index + 1 }} 页</span>
              <strong>{{ slide.title || '未命名页面' }}</strong>
            </button>
          </div>

          <div class="slide-focus-card">
            <div v-if="editable" class="edit-actions"><el-button size="small" @click="openEditor">编辑这一页</el-button><el-button size="small" @click="openVersions">历史版本</el-button></div>
            <div class="slide-top">
              <strong>第 {{ selectedSlideIndex + 1 }} 页</strong>
              <span>{{ currentSlide?.title || '未命名页面' }}</span>
            </div>
            <div v-if="questionLookup[selectedSlideIndex]" class="slide-question-flag">学生在这一页提了问题</div>
            <img
              v-if="currentSlideImage"
              :src="currentSlideImage"
              :alt="`PPT 第 ${selectedSlideIndex + 1} 页预览`"
              class="slide-image"
            />
            <div v-else class="slide-summary-card">
              <div v-for="(item, itemIndex) in currentSlide?.content?.slice(0, 4) || []" :key="`${selectedSlideIndex}-${itemIndex}`" class="slide-line">
                {{ item }}
              </div>
              <div v-if="!(currentSlide?.content?.length)" class="empty-text">当前页暂无摘要内容</div>
            </div>
          </div>
        </div>

        <div v-if="previewData.animations?.length" class="lesson-block">
          <div class="section-heading">动画设计</div>
          <div v-for="(item, index) in previewData.animations" :key="`animation-${index}`" class="slide-bullet">
            {{ item.slide_title || '通用页面' }}：{{ item.animation }}{{ item.purpose ? `（${item.purpose}）` : '' }}
          </div>
        </div>

        <div v-if="previewData.games?.length" class="lesson-block">
          <div class="section-heading">互动习题</div>
          <div v-for="(item, index) in previewData.games" :key="`game-${index}`" class="slide-bullet">
            {{ item.slide_title || '通用页面' }}：{{ item.game }}{{ item.purpose ? `（${item.purpose}）` : '' }}
          </div>
        </div>
      </div>

      <div v-else-if="activeMode === 'lesson' && previewData.lesson_plan" class="preview-section">
        <div class="lesson-block">
          <div class="section-heading">教学目标</div>
          <div v-for="(item, index) in previewData.lesson_plan.teaching_objectives || []" :key="`objective-${index}`" class="slide-bullet">{{ item }}</div>
        </div>
        <div class="lesson-block">
          <div class="section-heading">教学重点</div>
          <div v-for="(item, index) in previewData.lesson_plan.key_points || []" :key="`point-${index}`" class="slide-bullet">{{ item }}</div>
        </div>
        <div class="lesson-block">
          <div class="section-heading">教学难点</div>
          <div v-for="(item, index) in previewData.lesson_plan.difficulties || []" :key="`difficulty-${index}`" class="slide-bullet">{{ item }}</div>
        </div>
        <div class="lesson-block">
          <div class="section-heading">教学过程</div>
          <div v-for="(step, index) in previewData.lesson_plan.teaching_process || []" :key="`process-${index}`" class="process-card">
            <div class="process-top">
              <strong>{{ step.step || `环节 ${index + 1}` }}</strong>
              <span>{{ step.duration || '时长待定' }}</span>
            </div>
            <div class="process-content">{{ step.content || '暂无内容' }}</div>
          </div>
        </div>
      </div>

      <div v-else class="empty-text">当前类型暂无可预览的结构化内容。</div>
      
      <!-- Interactive Content Section -->
      <InteractiveContentPreview
        v-if="previewData?.interactive_content?.length"
        :content="previewData.interactive_content"
      />
    </div>
    <el-dialog v-model="editorVisible" title="修改当前页" width="min(640px, 94vw)" append-to-body>
      <p>只修改第 {{ selectedSlideIndex + 1 }} 页。其他页面保持原样，保存后可恢复历史版本。</p>
      <el-form label-position="top"><el-form-item label="页面标题"><el-input v-model="draft.title" maxlength="200" /></el-form-item><el-form-item label="页面要点（每行一条）"><el-input v-model="draft.content" type="textarea" :rows="8" /></el-form-item><el-form-item label="教师讲解备注"><el-input v-model="draft.notes" type="textarea" :rows="3" /></el-form-item></el-form>
      <template #footer><el-button @click="editorVisible = false">取消</el-button><el-button type="primary" :loading="saving" @click="saveSlide">保存此页</el-button></template>
    </el-dialog>
    <el-dialog v-model="versionsVisible" title="历史版本" width="min(560px, 94vw)" append-to-body>
      <p>当前版本 {{ previewData?.edit_revision || 0 }}。恢复会保存为一个新版本，也能再次恢复。</p>
      <p v-if="!versions.length">暂无历史编辑版本</p>
      <div v-for="item in versions" :key="item.revision" class="version-row"><span>版本 {{ item.revision }} · {{ item.saved_at ? new Date(item.saved_at + (item.saved_at.endsWith('Z') ? '' : 'Z')).toLocaleString() : '初始稿' }}</span><el-button :loading="saving" size="small" @click="restoreVersion(item.revision)">恢复此版本</el-button></div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { FullScreen, Close } from '@element-plus/icons-vue'
import InteractiveContentPreview from './InteractiveContentPreview.vue'
import { publicUrl } from '../config/api'
import { API_BASE } from '../config/api'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'

const props = defineProps({
  previewData: { type: Object, default: null },
  mode: { type: String, default: 'ppt' },
  modeOptions: { type: Array, default: () => ([
    { label: 'PPT', value: 'ppt' },
    { label: '教案', value: 'lesson' }
  ]) },
  title: { type: String, default: '生成预览' },
  emptyText: { type: String, default: '生成 PPT 或教案后，这里会显示结构化预览。' },
  imageStatus: { type: String, default: 'idle' },
  imageMessage: { type: String, default: '' },
  showModeSwitch: { type: Boolean, default: true },
  editable: { type: Boolean, default: false }
})

const emit = defineEmits(['update:mode', 'updated'])
const editorVisible = ref(false), versionsVisible = ref(false), saving = ref(false), versions = ref([])
const draft = ref({ title: '', content: '', notes: '' })
const openEditor = () => {
  draft.value = { title: currentSlide.value?.title || '', content: (currentSlide.value?.content || []).join('\n'), notes: currentSlide.value?.notes || '' }
  editorVisible.value = true
}
const saveSlide = async () => {
  if (!draft.value.title.trim()) { ElMessage.warning('请填写页面标题'); return }
  saving.value = true
  try {
    const result = await axios.put(`${API_BASE}/courseware/${encodeURIComponent(props.previewData.courseware_id)}/slide`, {
      expected_revision: props.previewData.edit_revision || 0, slide_index: selectedSlideIndex.value,
      title: draft.value.title.trim(), content: draft.value.content.split('\n').map(v => v.trim()).filter(Boolean), notes: draft.value.notes
    })
    emit('updated', result.data.data); editorVisible.value = false; ElMessage.success('当前页已保存，其他页面保持原样')
  } catch (error) { ElMessage.error(error.response?.data?.detail || '保存未完成，请重试') }
  finally { saving.value = false }
}
const openVersions = async () => {
  try { const result = await axios.get(`${API_BASE}/courseware/${encodeURIComponent(props.previewData.courseware_id)}/versions`); versions.value = result.data.data.versions; versionsVisible.value = true }
  catch { ElMessage.error('版本列表读取失败') }
}
const restoreVersion = async revision => {
  try { await ElMessageBox.confirm(`恢复版本 ${revision}？当前内容会保留为历史版本。`, '恢复版本') } catch { return }
  saving.value = true
  try {
    const result = await axios.post(`${API_BASE}/courseware/${encodeURIComponent(props.previewData.courseware_id)}/restore`, { expected_revision: props.previewData.edit_revision || 0, revision })
    emit('updated', result.data.data); versionsVisible.value = false; ElMessage.success('已恢复并保存为新版本')
  } catch (error) { ElMessage.error(error.response?.data?.detail || '恢复未完成') }
  finally { saving.value = false }
}

const selectedSlideIndex = ref(0)
const isFullscreen = ref(false)
const activeMode = computed(() => props.mode || 'ppt')
const questionMarkers = computed(() => props.previewData?.simulate_class?.question_markers || [])
const questionLookup = computed(() => {
  const lookup = {}
  for (const marker of questionMarkers.value) lookup[marker.slide_index] = marker
  return lookup
})
const slides = computed(() => props.previewData?.ppt_outline?.slides || [])
const currentSlide = computed(() => slides.value[selectedSlideIndex.value] || null)
const currentSlideImage = computed(() => publicUrl(props.previewData?.preview_image_urls?.[selectedSlideIndex.value] || ''))

const toggleFullscreen = () => {
  isFullscreen.value = !isFullscreen.value
}

watch(slides, value => {
  if (!value.length || selectedSlideIndex.value >= value.length) {
    selectedSlideIndex.value = 0
  }
}, { immediate: true })
</script>

<style scoped src="../styles/preview.css"></style>
