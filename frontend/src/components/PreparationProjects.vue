<template>
  <section class="preparation-projects">
    <div class="section-head"><div><h2>备课任务 <span class="project-count">{{ projects.length }}</span></h2><p>保存教学目标和参考资料，随时继续。</p></div><el-button type="primary" @click="newProject"><el-icon><Plus /></el-icon>新建备课</el-button></div>
    <p v-if="error" class="inline-alert" role="alert">{{ error }} <el-button text @click="load">重试</el-button></p>
    <el-skeleton v-if="loading" :rows="3" animated />
    <div v-else-if="!error && !projects.length" class="project-empty"><el-icon><Document /></el-icon><h3>准备你的第一堂课</h3><p>从课程主题开始，把资料和课件留在同一个任务里。</p><el-button @click="newProject">创建第一堂课</el-button></div>
    <div v-if="projects.length" class="project-filters"><el-segmented v-model="statusFilter" :options="statusOptions" aria-label="备课状态筛选" /><el-input v-model="query" clearable :prefix-icon="Search" placeholder="查找备课主题…" aria-label="查找备课主题" /></div>
    <div v-if="projects.length && !filteredProjects.length" class="quiet-empty"><h3>没有匹配的备课任务</h3><el-button text @click="query = ''; statusFilter = 'active'">清除筛选</el-button></div>
    <p v-if="projects.some(p => p.artifact_missing)">有备课任务的关联课件已被删除，可以继续该任务重新生成。</p>
    <div class="project-grid"><article v-for="item in filteredProjects" :key="item.id" class="project-card"><div class="project-card-top"><el-icon><Document /></el-icon><el-tag size="small" :type="item.status === 'reviewed' ? 'success' : 'info'">{{ { draft: '待核对草稿', reviewed: '教师已核对', archived: '已归档' }[item.status] }}</el-tag></div><h3>{{ item.topic }}</h3><p>{{ item.target_audience || '待补充对象' }} · {{ item.course_duration || '待补充时长' }}</p><p v-if="item.sources_changed" class="changed">参考资料有变化，请重新核对</p><div class="project-actions"><el-button text @click="continueProject(item)">继续备课<el-icon><ArrowRight /></el-icon></el-button><el-button text @click="editProject(item)">设置</el-button></div></article></div>
    <el-dialog v-model="visible" :title="editing ? '备课设置' : '新建备课'" width="min(620px, 94vw)">
      <el-form label-position="top"><el-form-item label="教学主题"><el-input v-model="form.topic" maxlength="120" placeholder="例如：缓存淘汰策略" /></el-form-item><el-form-item label="授课对象"><el-input v-model="form.target_audience" maxlength="120" placeholder="例如：计算机专业大二学生" /></el-form-item><el-form-item label="课程时长"><el-input v-model="form.course_duration" maxlength="60" placeholder="例如：20 分钟" /></el-form-item><el-form-item label="教学目标（每行一条）"><el-input v-model="objectives" type="textarea" :rows="3" /></el-form-item>
      <el-form-item label="资料范围"><el-switch v-model="allSources" active-text="我的全部资料" /><el-select v-if="!allSources" v-model="form.knowledge_ids" multiple placeholder="仅使用所选资料；空选表示不检索" style="width:100%"><el-option v-for="item in knowledge" :key="item.id" :label="item.filename" :value="item.id" /></el-select></el-form-item>
      <el-form-item label="核对状态"><el-select v-model="form.status"><el-option label="待核对草稿" value="draft" /><el-option label="教师已核对" value="reviewed" /><el-option label="已归档" value="archived" /></el-select></el-form-item></el-form>
      <template #footer><el-button v-if="editing" type="danger" plain @click="remove">删除备课记录</el-button><el-button @click="visible = false">取消</el-button><el-button type="primary" :loading="saving" @click="save">保存备课</el-button></template>
    </el-dialog>
  </section>
</template>
<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Document, ArrowRight, Search } from '@element-plus/icons-vue'
import { API_BASE } from '../config/api'
import { useUserStore } from '../stores/user'
const router = useRouter(), user = useUserStore()
const projects = ref([]), knowledge = ref([]), error = ref(''), visible = ref(false), saving = ref(false)
const loading = ref(false), query = ref(''), statusFilter = ref('active')
const statusOptions = [{ label: '进行中', value: 'active' }, { label: '已归档', value: 'archived' }, { label: '全部', value: 'all' }]
const filteredProjects = computed(() => projects.value.filter(item =>
  (statusFilter.value === 'all' || (statusFilter.value === 'archived' ? item.status === 'archived' : item.status !== 'archived')) &&
  `${item.topic} ${item.target_audience || ''}`.toLowerCase().includes(query.value.trim().toLowerCase())))
const editing = ref(null), objectives = ref(''), allSources = ref(true), form = ref({})
const load = async () => {
  loading.value = true
  try { const result = await axios.get(`${API_BASE}/projects`); projects.value = result.data.data; error.value = '' }
  catch { error.value = '备课列表读取失败，请刷新重试' }
  finally { loading.value = false }
}
const loadKnowledge = async () => {
  if (user.isGuestUser) return
  try { knowledge.value = (await axios.get(`${API_BASE}/knowledge/list`)).data.data } catch { ElMessage.warning('资料列表未读取，可稍后设置范围') }
}
const newProject = () => {
  editing.value = null; form.value = { topic: '', target_audience: '', course_duration: '', knowledge_ids: [], status: 'draft' }
  objectives.value = ''; allSources.value = true; visible.value = true; loadKnowledge()
}
const editProject = item => {
  editing.value = item; form.value = { ...item, knowledge_ids: item.knowledge_ids ? [...item.knowledge_ids] : [] }
  objectives.value = item.teaching_objectives.join('\n'); allSources.value = item.knowledge_ids === null; visible.value = true; loadKnowledge()
}
const continueProject = item => router.push({ path: '/ai-dialogue', query: { project: item.id } })
const remove = async () => {
  try { await ElMessageBox.confirm('仅删除备课任务记录。课件、原始资料和导出副本仍需在资料管理中单独处理。', '删除备课记录') } catch { return }
  try { await axios.delete(`${API_BASE}/projects/${editing.value.id}`); visible.value = false; await load(); ElMessage.success('备课记录已删除') }
  catch { ElMessage.error('删除失败，请刷新后重试') }
}
const save = async () => {
  if (saving.value) return
  if (!form.value.topic.trim()) { ElMessage.warning('请填写教学主题'); return }
  saving.value = true
  try {
    const payload = { ...form.value, teaching_objectives: objectives.value.split('\n').map(v => v.trim()).filter(Boolean), knowledge_ids: allSources.value ? null : form.value.knowledge_ids, expected_revision: editing.value?.revision || 0 }
    const result = editing.value ? await axios.put(`${API_BASE}/projects/${editing.value.id}`, payload) : await axios.post(`${API_BASE}/projects`, payload)
    visible.value = false; await load(); ElMessage.success('备课任务已保存')
    if (!editing.value) continueProject(result.data.data)
  } catch (e) { ElMessage.error(typeof e.response?.data?.detail === 'string' ? e.response.data.detail : '保存未完成，请检查输入后重试') }
  finally { saving.value = false }
}
onMounted(load)
</script>
<style scoped>
.preparation-projects { padding: 0; }
.project-count { font-size:12px; color:var(--ui-muted); font-weight:400; margin-left:8px; }
.project-filters { display:flex; justify-content:space-between; gap:16px; margin-bottom:18px; }
.project-filters :deep(.el-input) { width:210px; }
.project-empty { display:flex; flex-direction:column; align-items:center; justify-content:center; min-height:208px; border:1px dashed var(--ui-line-strong); border-radius:12px; background:#fcfcfa; padding:24px; text-align:center; }
.project-empty > .el-icon { font-size:26px; color:#a4a499; margin-bottom:12px; }
.project-empty h3 { margin:0; font-size:14px; font-weight:500; }
.project-empty p { margin:9px 0 18px; color:var(--ui-muted); font-size:12px; line-height:1.7; }
.project-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(min(250px,100%),1fr)); gap:14px; }
.project-card { border:1px solid var(--ui-line); border-radius:10px; padding:20px; min-width:0; }
.project-card:hover { border-color:var(--ui-line-strong); }
.project-card-top { display:flex; align-items:center; justify-content:space-between; margin-bottom:22px; }
.project-card-top > .el-icon { font-size:22px; color:var(--ui-muted); }
.project-card h3 { margin:0 0 8px; font-size:15px; font-weight:500; overflow-wrap:anywhere; }
.project-card p { margin:8px 0; color:var(--ui-muted); font-size:12px; line-height:1.7; }
.project-actions { display:flex; justify-content:space-between; margin-top:20px; }
.project-actions .el-button { padding:4px 0; height:28px; font-size:12px; }
.project-actions .el-icon { margin-left:6px; }
.project-card .changed { color:var(--el-color-warning); }
</style>
