<template>
  <div class="knowledge-base">
    <el-card class="card">
      <div class="page-header">
        <h2>教学资源库</h2>
        <p>资料仅当前账号可见。上传文字资料后，可在这里检索，也可在对话中引用。</p>
      </div>

      <el-tabs v-model="activeTab" @tab-change="handleTabChange" style="margin-bottom: 20px">
        <el-tab-pane label="教学资源" name="user"></el-tab-pane>
        <el-tab-pane label="已收藏资料" name="favorites"></el-tab-pane>
      </el-tabs>
      
      <el-upload
        v-if="activeTab === 'user'"
        :auto-upload="true"
        :on-success="handleUploadSuccess"
        :on-error="handleUploadError"
        :file-list="fileList"
        :action="'/api/knowledge/upload'"
        :headers="uploadHeaders"
        accept=".txt,.md,.csv,.pptx,.ppt,.docx,.doc,.pdf,.mp4,.mov,.avi,.mkv,.webm,.png,.jpg,.jpeg"
        class="upload-area"
      >
        <el-button size="small" type="primary">
          <el-icon><Upload /></el-icon>
          上传文件
        </el-button>
      </el-upload>
      
      <el-table :data="filteredFileList" style="width: 100%; margin-top: 20px">
        <el-table-column prop="displayId" label="ID" width="80"></el-table-column>
        <el-table-column prop="name" label="文件名"></el-table-column>
        <el-table-column label="大小" width="120">
          <template #default="{ row }">
            {{ formatFileSize(row.size) }}
          </template>
        </el-table-column>
        <el-table-column prop="uploadTime" label="上传时间" width="180"></el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'completed' ? 'success' : 'warning'">
              {{ row.status === 'completed' ? '可检索' : '未提取文字' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220">
          <template #default="{ row }">
            <el-button size="small" type="primary" @click="searchKnowledge(row.id)">
              检索
            </el-button>
            <el-button size="small" type="warning" @click="toggleFavorite(row.id)">
              {{ row.is_favorite ? '取消收藏' : '收藏' }}
            </el-button>
            <el-button size="small" type="danger" @click="deleteKnowledge(row.id)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      
      <!-- 检索对话框 -->
      <el-dialog
        v-model="searchDialogVisible"
        title="文件检索"
        width="500px"
      >
        <el-form :model="searchForm" label-width="80px">
          <el-form-item label="检索内容">
            <el-input v-model="searchForm.query" placeholder="请输入检索内容"></el-input>
          </el-form-item>
        </el-form>
        
        <div class="search-results" v-if="searchResults.length > 0">
          <h4>检索结果</h4>
          <div v-for="(result, index) in searchResults" :key="index" class="search-result-item">
            <div class="result-title">{{ result.title || result.filename }}</div>
            <div class="result-content">{{ result.content }}</div>
            <div class="result-score">来源：{{ result.location }} · 排序分 {{ result.score.toFixed(4) }}</div>
          </div>
        </div>
        
        <template #footer>
          <div class="dialog-footer">
            <el-button @click="searchDialogVisible = false">取消</el-button>
            <el-button type="primary" @click="doSearch">检索</el-button>
          </div>
        </template>
      </el-dialog>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { Upload } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'

const knowledgeList = ref([])
const fileList = ref([])
const searchDialogVisible = ref(false)
const searchForm = ref({
  query: '',
  knowledgeId: ''
})
const searchResults = ref([])
const activeTab = ref('user')

const uploadHeaders = computed(() => {
  const token = window.sessionStorage.getItem('token') || ''
  return token ? { Authorization: `Bearer ${token}` } : {}
})

// 计算属性，根据当前标签过滤文件列表
const filteredFileList = computed(() => {
  const files = activeTab.value === 'user'
    ? knowledgeList.value.filter(file => file.source === 'user')
    : knowledgeList.value.filter(file => file.is_favorite)

  return files.map((file, index) => ({
    ...file,
    displayId: String(index + 1).padStart(2, '0')
  }))
})

/** 列表接口字段 -> 表格行 */
const mapKnowledgeRow = (k) => ({
  id: k.id,
  name: k.filename,
  size: k.size || 0,
  uploadTime: k.created_at || '—',
  status: k.status === 'unparsed' ? 'unparsed' : 'completed',
  source: 'user',
  is_favorite: Boolean(k.favorite),
})

const fetchKnowledgeList = async () => {
  try {
    const response = await axios.get('/api/knowledge/list')
    if (response.data.code === 0) {
      knowledgeList.value = (response.data.data || []).map(mapKnowledgeRow)
    }
  } catch (error) {
    console.error('获取文件列表失败:', error)
    knowledgeList.value = []
    ElMessage.error('获取文件列表失败，请重新登录后再试')
  }
}

const handleUploadSuccess = (response, file, fileList) => {
  if (response?.code === 0) {
    ElMessage.success('上传成功')
    fetchKnowledgeList()
  } else {
    ElMessage.error(response?.message || '上传失败')
  }
}

const handleUploadError = (error, file, fileList) => {
  console.error('上传失败:', error)
  ElMessage.error('上传失败，请确认登录状态后重试')
}

const handleTabChange = (tab) => {
  activeTab.value = tab
  // 可以在这里添加切换标签时的逻辑
}

const searchKnowledge = (knowledgeId) => {
  searchForm.value.knowledgeId = knowledgeId
  searchDialogVisible.value = true
}

const doSearch = async () => {
  try {
    const fd = new FormData()
    fd.append('query', searchForm.value.query || '')
    const kid = searchForm.value.knowledgeId
    if (kid !== '' && kid != null) {
      fd.append('knowledgeId', String(kid))
    }
    const response = await axios.post('/api/knowledge/search', fd)
    if (response.data.code === 0) {
      searchResults.value = (response.data.data || []).map((r) => ({
        title: r.filename || r.title,
        content: r.content || '',
        score: r.score ?? 0,
        location: r.citation?.location || '正文片段',
      }))
    }
  } catch (error) {
    console.error('检索失败:', error)
    searchResults.value = []
    ElMessage.error(error.response?.data?.detail || '检索失败，请稍后重试')
  }
}

const toggleFavorite = async (id) => {
  try {
    const response = await axios.put(`/api/knowledge/favorite/${id}`)
    if (response.data.code === 0) {
      const file = knowledgeList.value.find((item) => item.id === id)
      if (file && response.data.data) {
        file.is_favorite = Boolean(response.data.data.favorite)
      }
    }
  } catch (error) {
    console.error('切换收藏状态失败:', error)
    ElMessage.error(error.response?.data?.detail || '收藏未保存，请重试')
  }
}

const deleteKnowledge = async (id) => {
  try {
    const response = await axios.delete(`/api/knowledge/delete/${id}`)
    if (response.data.code === 0) {
      console.log('删除成功')
      fetchKnowledgeList()
    }
  } catch (error) {
    console.error('删除失败:', error)
  }
}

const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

onMounted(() => {
  fetchKnowledgeList()
})
</script>

<style scoped>
.knowledge-base {
  height: 100%;
  padding: 4px;
}

.card {
  border: 1px solid rgba(96, 165, 250, 0.3);
  border-radius: 24px;
  box-shadow: 0 20px 50px rgba(59, 130, 246, 0.08);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(239, 246, 255, 0.96));
}

.knowledge-base :deep(.el-card__body) {
  padding: 22px;
}

.knowledge-base :deep(.el-table) {
  --el-table-header-bg-color: #eff6ff;
  --el-table-row-hover-bg-color: #dbeafe;
  border-radius: 18px;
  overflow: hidden;
}

.knowledge-base :deep(.el-table th.el-table__cell) {
  color: #1e40af;
  font-weight: 700;
}

.knowledge-base :deep(.el-tabs__item.is-active) {
  color: #3b82f6;
}

.knowledge-base :deep(.el-tabs__active-bar) {
  background-color: #3b82f6;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.search-results {
  margin-top: 20px;
}

.search-result-item {
  padding: 15px;
  border: 1px solid rgba(96, 165, 250, 0.3);
  border-radius: 16px;
  margin-bottom: 10px;
  background: linear-gradient(180deg, #f0f9ff, #eff6ff);
}

.result-title {
  font-weight: bold;
  margin-bottom: 5px;
  color: #3b82f6;
}

.result-content {
  margin-bottom: 5px;
  font-size: 14px;
  line-height: 1.4;
}

.result-score {
  font-size: 12px;
  color: #666;
  text-align: right;
}

.dialog-footer {
  width: 100%;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
