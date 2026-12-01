<template>
  <div class="files-page workspace-page">
    <header class="page-intro">
      <div><h1>你的教学资料</h1><p>整理讲义与教材，也可以查看对话附件和生成的课件。</p></div>
      <div class="page-intro-actions">
        <el-button @click="managerVisible = true">附件与课件</el-button>
        <el-upload :action="API_BASE + '/knowledge/upload'" :headers="uploadHeaders" :show-file-list="false" :on-success="uploadSuccess" :on-error="uploadError" :before-upload="beforeUpload" :disabled="uploading" accept=".txt,.md,.csv,.pptx,.ppt,.docx,.doc,.pdf,.mp4,.mov,.avi,.mkv,.webm,.png,.jpg,.jpeg">
          <el-button type="primary" :loading="uploading" :disabled="uploading"><el-icon><Plus /></el-icon>上传资料</el-button>
        </el-upload>
      </div>
    </header>
    <p class="upload-guidance">单份不超过 {{ formatSize(uploadLimit) }}。TXT、Markdown、Word、PPTX 和文字 PDF 可提取正文；图片不做 OCR，视频不做转写，旧版 Office 文件请先转换格式。</p>
    <div class="files-toolbar">
      <el-tabs v-model="activeTab"><el-tab-pane label="全部资料" name="all" /><el-tab-pane label="我的收藏" name="favorites" /></el-tabs>
      <el-input v-model="filter" clearable placeholder="按文件名查找…" aria-label="搜索文件" :prefix-icon="Search" />
    </div>
    <p v-if="error" class="inline-alert" role="alert">{{ error }}<el-button text @click="load">重试</el-button></p>
    <el-table v-loading="loading" :data="rows" class="files-table" row-key="id">
      <el-table-column label="文件" min-width="230"><template #default="{ row }"><div class="file-name"><el-icon><Document /></el-icon><div><strong>{{ row.filename }}</strong><small>{{ formatSize(row.size) }} · {{ formatTime(row.created_at) }}</small><small v-if="row.hint" class="file-hint">{{ row.hint }}</small></div></div></template></el-table-column>
      <el-table-column label="状态" width="98"><template #default="{ row }"><el-tag size="small" :type="row.status === 'unparsed' ? 'warning' : 'success'">{{ row.status === 'unparsed' ? '未提取文字' : '可检索' }}</el-tag></template></el-table-column>
      <el-table-column label="操作" width="185" align="right"><template #default="{ row }"><div class="file-actions"><el-button text size="small" :disabled="row.status === 'unparsed'" @click="openSearch(row)">检索</el-button><el-button text size="small" @click="favorite(row)">{{ row.favorite ? '取消收藏' : '收藏' }}</el-button><el-button text size="small" type="danger" @click="remove(row)">删除</el-button></div></template></el-table-column>
      <template #empty><div v-if="!error && !loading" class="quiet-empty"><el-icon><FolderOpened /></el-icon><h3>{{ filter ? '没有匹配的资料' : activeTab === 'favorites' ? '还没有收藏资料' : '资料库准备好了' }}</h3><p>{{ filter ? '换个文件名试试。' : activeTab === 'favorites' ? '收藏常用讲义，下次更容易找到。' : '上传一份讲义或教材，为下一堂课做准备。' }}</p></div></template>
    </el-table>
    <div class="file-footer"><span>{{ rows.length }} 份资料</span><span><el-icon><Lock /></el-icon>仅当前账号可见</span></div>
    <el-dialog v-model="searchVisible" title="在资料中检索" width="600px">
      <p class="search-source">{{ selectedFile?.filename }}</p>
      <el-input v-model="query" placeholder="输入需要查找的知识点…" aria-label="检索知识点" @keyup.enter="search" />
      <div v-if="results.length" class="search-results"><article v-for="(item, index) in results" :key="index"><div class="result-source">{{ item.citation?.location || '正文片段' }}</div><p>{{ item.content }}</p></article></div>
      <div v-else-if="searched" class="quiet-empty"><h3>暂未找到匹配的片段</h3><p>试试资料中的原词或更短的关键词。</p></div>
      <template #footer><el-button @click="searchVisible = false">关闭</el-button><el-button type="primary" :loading="searching" :disabled="!query.trim()" @click="search">检索</el-button></template>
    </el-dialog>
    <SourceManager v-model="managerVisible" title="附件与课件" :allow-attach="false" :show-scope="false" @open-courseware="openCourseware" @courseware-deleted="id => { if (previewData?.courseware_id === id) previewVisible = false }" />
    <el-dialog v-model="previewVisible" title="课件预览与编辑" fullscreen destroy-on-close><CoursewarePreviewWorkbench v-model:mode="previewMode" :preview-data="previewData" editable @updated="data => previewData = data" /></el-dialog>
  </div>
</template>
<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search, Document, FolderOpened, Lock } from '@element-plus/icons-vue'
import { API_BASE } from '../config/api'
import { authHeaders } from '../config/session'
import SourceManager from '../components/SourceManager.vue'
import CoursewarePreviewWorkbench from '../components/CoursewarePreviewWorkbench.vue'
const files = ref([]), loading = ref(false), uploading = ref(false), error = ref('')
const uploadLimit = ref(20 * 1024 * 1024)
const pendingFavorites = new Set()
let searchVersion = 0
const activeTab = ref('all'), filter = ref(''), managerVisible = ref(false)
const searchVisible = ref(false), selectedFile = ref(null), query = ref(''), results = ref([]), searching = ref(false), searched = ref(false)
const previewVisible = ref(false), previewData = ref(null), previewMode = ref('ppt')
const uploadHeaders = computed(authHeaders)
const beforeUpload = file => {
  if (uploading.value) return false
  if (!file.size || file.size > uploadLimit.value) { ElMessage.warning(`请选择非空且不超过 ${formatSize(uploadLimit.value)} 的文件`); return false }
  uploading.value = true
  return true
}
const rows = computed(() => files.value.filter(item => (activeTab.value !== 'favorites' || item.favorite) && item.filename.toLowerCase().includes(filter.value.trim().toLowerCase())))
const load = async () => {
  loading.value = true; error.value = ''
  try { files.value = (await axios.get(API_BASE + '/knowledge/list')).data.data || [] }
  catch { error.value = '资料列表读取失败，请重试。' }
  finally { loading.value = false }
}
const uploadSuccess = response => {
  uploading.value = false
  if (response?.code === 0) { if (response.data?.status === 'unparsed') ElMessage.warning(response.data.hint || '原件已保存，但未提取到正文，暂时不能检索'); else ElMessage.success('资料已上传，可用于检索'); load() }
  else { ElMessage.error(response?.message || '上传未完成，请重试') }
}
const uploadError = error => {
  uploading.value = false
  let detail = '上传失败，请检查文件和登录状态后重试'
  try { const data = JSON.parse(error?.message || '{}'); if (typeof data.detail === 'string') detail = data.detail } catch { /* retain readable fallback */ }
  ElMessage.error(detail)
}
const favorite = async item => {
  if (pendingFavorites.has(item.id)) return
  pendingFavorites.add(item.id)
  try { const result = (await axios.put(API_BASE + '/knowledge/favorite/' + item.id)).data; if (result.code !== 0) throw new Error(); item.favorite = Boolean(result.data.favorite) }
  catch { ElMessage.error('收藏未保存，请重试') }
  finally { pendingFavorites.delete(item.id) }
}
const remove = async item => {
  try { await ElMessageBox.confirm('删除“' + item.filename + '”及其检索索引？已生成的课件和导出副本仍会保留。', '删除资料', { confirmButtonText: '删除资料', cancelButtonText: '取消', type: 'warning' }) } catch { return }
  try { const response = await axios.delete(API_BASE + '/knowledge/delete/' + item.id); if (response.data.code !== 0) throw new Error(); await load(); ElMessage.success('资料已删除') }
  catch { ElMessage.error('删除未完成，请刷新后重试') }
}
const openSearch = item => { searchVersion++; searching.value = false; selectedFile.value = item; query.value = ''; results.value = []; searched.value = false; searchVisible.value = true }
const search = async () => {
  if (!query.value.trim() || searching.value) return
  searching.value = true
  const version = ++searchVersion
  results.value = []; searched.value = false
  try { const body = new FormData(); body.append('query', query.value.trim()); body.append('knowledgeId', selectedFile.value.id); const response = await axios.post(API_BASE + '/knowledge/search', body); if (response.data.code !== 0) throw new Error(); if (version !== searchVersion) return; results.value = response.data.data || []; searched.value = true }
  catch { if (version === searchVersion) ElMessage.error('检索未完成，请重试') }
  finally { if (version === searchVersion) searching.value = false }
}
const openCourseware = async id => {
  try { previewData.value = (await axios.get(API_BASE + '/courseware/preview/' + encodeURIComponent(id))).data.data; previewMode.value = 'ppt'; previewVisible.value = true }
  catch { ElMessage.error('课件读取失败，请刷新后重试') }
}
const formatSize = value => { const bytes = Number(value) || 0; return bytes < 1024 ? bytes + ' B' : bytes < 1048576 ? (bytes / 1024).toFixed(1) + ' KB' : (bytes / 1048576).toFixed(1) + ' MB' }
const formatTime = value => { if (!value) return '时间未知'; const date = new Date(value); return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString('zh-CN') }
onMounted(() => { load(); axios.get(API_BASE + '/llm/status').then(response => { const limit = Number(response.data.data?.max_upload_bytes); if (limit > 0) uploadLimit.value = limit }).catch(() => null) })
onUnmounted(() => { searchVersion++ })
</script>
<style scoped>
.files-toolbar { display:flex; align-items:center; gap:24px; justify-content:space-between; margin-bottom:20px; }
.upload-guidance { margin:-14px 0 24px; color:var(--ui-muted); font-size:11px; line-height:1.8; }
.files-toolbar :deep(.el-tabs) { flex:1; min-width:0; }
.files-toolbar :deep(.el-tabs__header) { margin:0; }
.files-toolbar > :deep(.el-input) { width:210px; }
.files-table { min-height:300px; }
.file-name { display:flex; align-items:center; gap:13px; padding:4px 0; min-width:0; }
.file-name > .el-icon { font-size:22px; color:#95958b; flex-shrink:0; }
.file-name > div { min-width:0; }
.file-name strong { display:block; font-size:13px; font-weight:400; color:var(--ui-text); overflow-wrap:anywhere; line-height:1.7; }
.file-name small { display:block; margin-top:5px; font-size:11px; color:var(--ui-muted); }
.file-actions { display:flex; justify-content:flex-end; gap:3px; }
.file-actions :deep(.el-button) { padding:5px; margin:0; height:27px; font-size:12px; }
.file-footer { display:flex; justify-content:space-between; margin-top:18px; color:var(--ui-muted); font-size:11px; }
.file-footer > span:last-child { display:flex; align-items:center; gap:5px; }
.search-source { margin:0 0 16px; color:var(--ui-muted); font-size:12px; overflow-wrap:anywhere; }
.search-results { margin-top:20px; }
.search-results article { border:1px solid var(--ui-line); border-radius:8px; padding:14px; margin-bottom:12px; }
.result-source { font-size:11px; color:var(--ui-muted); }
.search-results p { margin:7px 0 0; white-space:pre-wrap; overflow-wrap:anywhere; font-size:13px; line-height:1.85; }
@media (max-width:1100px) { .page-intro-actions { flex-wrap:wrap; } .files-toolbar { gap:16px; } .files-toolbar > :deep(.el-input) { width:180px; } }
</style>
