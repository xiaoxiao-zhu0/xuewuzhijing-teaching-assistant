<template>
  <el-dialog v-model="visible" :title="title" width="min(680px, 94vw)">
    <p class="manager-intro">在这里整理上传的附件和生成的课件。聊天中的 × 只取消引用；删除原件需要单独确认。</p>
    <template v-if="!isGuest && showScope">
      <h3>知识库检索范围</h3>
      <el-radio-group v-model="scopeMode" @change="changeScope">
        <el-radio value="all">我的全部资料</el-radio>
        <el-radio value="selected">仅选择的资料</el-radio>
      </el-radio-group>
      <el-select v-if="scopeMode === 'selected'" :model-value="selectedIds || []" multiple placeholder="请选择资料；空选表示不检索知识库" style="width:100%" @update:model-value="value => emit('update:selectedIds', value)">
        <el-option v-for="item in knowledge" :key="item.id" :label="item.filename" :value="item.id" />
      </el-select>
    </template>
    <h3>聊天上传附件</h3>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="!assets.length">暂无上传附件</p>
    <div v-for="item in assets" :key="item.asset_id" class="asset-row">
      <div class="asset-name">{{ item.filename }}<small>{{ Math.ceil(item.size / 1024) }} KB · {{ item.status === 'deletion_pending' ? '待删除，已禁止引用' : '可引用' }}</small></div>
      <el-button v-if="allowAttach && item.status === 'ready'" size="small" @click="emit('attach', item)">引用</el-button>
      <el-button size="small" type="danger" plain :loading="busy === item.asset_id" @click="remove(item)">{{ item.status === 'deletion_pending' ? '重试删除' : '删除原件' }}</el-button>
    </div>
    <h3>生成的课件</h3>
    <p v-if="!courseware.length">暂无生成课件</p>
    <div v-for="item in courseware" :key="item.courseware_id" class="asset-row"><div class="asset-name">{{ item.title }}<small>版本 {{ item.revision }} · {{ item.status === 'deletion_pending' ? '等待重试删除' : '已保存' }}</small></div><el-button v-if="item.status === 'ready'" size="small" @click="emit('openCourseware', item.courseware_id); visible = false">打开</el-button><el-button size="small" type="danger" plain @click="removeCourseware(item)">{{ item.status === 'deletion_pending' ? '重试删除' : '删除课件' }}</el-button></div>
    <details class="privacy-details"><summary>本机存储与数据说明</summary><p class="privacy-copy">本机资料库未加密，请使用系统磁盘加密保护电脑和备份。离线模式不向模型服务发送数据。在线模式会发送输入和历史消息；资料授权开关仅控制额外的检索原文。已导出的文件、课件副本和备份需要分别处理。</p></details>
    <p v-if="usage">个人空间约 {{ Math.ceil(usage.user_bytes / 1048576) }} / {{ Math.floor(usage.user_limit_bytes / 1048576) }} MB；本机总空间 {{ Math.ceil(usage.total_bytes / 1048576) }} / {{ Math.floor(usage.total_limit_bytes / 1048576) }} MB（含原件、课件、版本与缓存）。</p>
    <template #footer><el-button @click="load">刷新</el-button><el-button type="primary" @click="visible = false">完成</el-button></template>
  </el-dialog>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'
import { API_BASE } from '../config/api'
const props = defineProps({ modelValue: Boolean, selectedIds: { default: null }, isGuest: Boolean, title: { type: String, default: '资料与课件' }, allowAttach: { type: Boolean, default: true }, showScope: { type: Boolean, default: true } })
const emit = defineEmits(['update:modelValue', 'update:selectedIds', 'attach', 'deleted', 'openCourseware', 'coursewareDeleted'])
const visible = computed({ get: () => props.modelValue, set: v => emit('update:modelValue', v) })
const assets = ref([]), knowledge = ref([]), error = ref(''), busy = ref('')
const usage = ref(null)
const courseware = ref([])
const scopeMode = ref(props.selectedIds === null ? 'all' : 'selected')
const changeScope = mode => emit('update:selectedIds', mode === 'all' ? null : [])
const load = async () => {
  error.value = ''
  try {
    const results = await Promise.all([axios.get(`${API_BASE}/file/assets`), props.isGuest || !props.showScope ? Promise.resolve(null) : axios.get(`${API_BASE}/knowledge/list`), axios.get(`${API_BASE}/storage/status`), axios.get(`${API_BASE}/courseware`)])
    assets.value = results[0].data.data || []
    knowledge.value = results[1]?.data.data || []
    usage.value = results[2].data.data
    courseware.value = results[3].data.data
  } catch { error.value = '资料列表读取失败，请重试' }
}
watch(visible, value => { if (value) { scopeMode.value = props.selectedIds === null ? 'all' : 'selected'; load() } })
const remove = async item => {
  try { await ElMessageBox.confirm(`删除“${item.filename}”的上传原件？课件副本和备份不会随之删除。`, '删除原件', { type: 'warning' }) } catch { return }
  busy.value = item.asset_id
  try {
    const result = await axios.delete(`${API_BASE}/file/assets/${encodeURIComponent(item.asset_id)}`)
    emit('deleted', item.asset_id)
    ElMessage.info(result.data.message)
    await load()
  } catch { ElMessage.error('删除未完成，记录保留，可稍后重试') }
  finally { busy.value = '' }
}
const removeCourseware = async item => {
  try { await ElMessageBox.confirm(`删除“${item.title}”及其历史版本和预览？此操作不能在应用内恢复。原始资料、独立资源、备份和已下载副本需分别处理。`, '删除课件', { type: 'warning' }) } catch { return }
  try {
    const result = await axios.delete(`${API_BASE}/courseware/${encodeURIComponent(item.courseware_id)}`)
    emit('coursewareDeleted', item.courseware_id); ElMessage.info(result.data.message); await load()
  } catch { ElMessage.error('删除未完成，可刷新后重试') }
}
</script>
<style scoped>
.manager-intro { margin:0 0 24px; color:var(--ui-muted); font-size:12px; line-height:1.8; }
h3 { margin:24px 0 12px; font-size:14px; font-weight:500; }
p { color:var(--ui-muted); font-size:12px; line-height:1.8; }
.asset-row { display:flex; align-items:center; gap:8px; padding:15px 0; border-bottom:1px solid var(--ui-line); }
.asset-name { flex:1; min-width:0; overflow-wrap:anywhere; font-size:13px; color:var(--ui-text); }
small { display:block; color:var(--ui-muted); margin-top:5px; font-size:11px; }
.privacy-details { margin-top:24px; padding:14px; background:var(--ui-surface); border-radius:8px; color:var(--ui-muted); font-size:12px; }
.privacy-details summary { cursor:pointer; }
.privacy-copy { margin:10px 0 0; line-height:1.8; }
</style>
