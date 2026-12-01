<template>
  <div class="interactive-preview">
    <div class="preview-header">
      <h4>互动内容</h4>
      <el-tag v-if="content.length > 0" type="success">{{ content.length }} 个</el-tag>
      <el-tag v-else type="info">无互动内容</el-tag>
    </div>
    
    <div v-if="content.length === 0" class="empty-state">
      <el-empty description="暂无互动内容">
        <template #description>
          <p>生成PPT时如包含互动习题或动画，将在此显示</p>
        </template>
      </el-empty>
    </div>
    
    <div v-else class="content-list">
      <el-card
        v-for="(item, index) in content"
        :key="index"
        class="content-card"
        shadow="hover"
      >
        <div class="content-header">
          <div class="content-type">
            <el-icon v-if="item.type === 'html5_game'" class="type-icon"><VideoPlay /></el-icon>
            <el-icon v-else-if="item.type === 'html5_animation'" class="type-icon"><Film /></el-icon>
            <span>{{ getTypeLabel(item.type) }}</span>
          </div>
          <el-tag size="small" type="info">{{ item.game_type || item.animation_type }}</el-tag>
        </div>
        
        <div class="content-info">
          <h5 class="content-title">{{ item.content?.title || item.topic }}</h5>
          <p class="content-desc">{{ item.content?.description || '互动教学资源' }}</p>
        </div>
        
        <div class="content-actions">
          <el-button
            type="primary"
            size="small"
            @click="previewContent(item)"
          >
            <el-icon><View /></el-icon>
            预览
          </el-button>
          <el-button
            size="small"
            @click="openInNewTab(item)"
          >
            <el-icon><Link /></el-icon>
            新窗口打开
          </el-button>
        </div>
        
        <div class="ppt-integration">
          <el-divider content-position="left">PPT集成方式</el-divider>
          <div class="integration-methods">
            <el-tooltip content="在PPT中插入超链接，放映时点击打开">
              <el-button size="small" text @click="copyLink(item)">
                <el-icon><DocumentCopy /></el-icon>
                复制链接
              </el-button>
            </el-tooltip>
            <el-tooltip content="下载HTML文件后嵌入PPT">
              <el-button size="small" text @click="downloadFile(item)">
                <el-icon><Download /></el-icon>
                下载文件
              </el-button>
            </el-tooltip>
          </div>
        </div>
      </el-card>
    </div>
    
    <!-- Preview Dialog -->
    <el-dialog
      v-model="previewVisible"
      title="互动内容预览"
      width="90%"
      :fullscreen="isFullscreen"
      destroy-on-close
    >
      <template #header>
        <div class="dialog-header">
          <span>互动内容预览</span>
          <el-button
            text
            @click="isFullscreen = !isFullscreen"
          >
            <el-icon><FullScreen /></el-icon>
            {{ isFullscreen ? '退出全屏' : '全屏' }}
          </el-button>
        </div>
      </template>
      
      <div class="preview-frame-container">
        <iframe
          v-if="previewUrl"
          :src="previewUrl"
          class="preview-frame"
          frameborder="0"
          sandbox="allow-scripts"
          referrerpolicy="no-referrer"
          allowfullscreen
        ></iframe>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  VideoPlay,
  Film,
  View,
  Link,
  DocumentCopy,
  Download,
  FullScreen
} from '@element-plus/icons-vue'
import { publicUrl } from '../config/api'

const props = defineProps({
  content: {
    type: Array,
    default: () => []
  }
})

const previewVisible = ref(false)
const previewUrl = ref('')
const isFullscreen = ref(false)

const getTypeLabel = (type) => {
  const labels = {
    'html5_game': '互动习题',
    'html5_animation': '动画演示'
  }
  return labels[type] || type
}

const previewContent = (item) => {
  previewUrl.value = publicUrl(item.url || '')
  previewVisible.value = true
}

const openInNewTab = (item) => {
  const url = item.url || ''
  if (url) {
    window.open(publicUrl(url), '_blank', 'noopener,noreferrer')
  } else {
    ElMessage.warning('链接不可用')
  }
}

const copyLink = (item) => {
  const url = publicUrl(item.url || '')
  navigator.clipboard.writeText(url).then(() => {
    ElMessage.success('链接已复制到剪贴板')
  }).catch(() => {
    ElMessage.error('复制失败')
  })
}

const downloadFile = (item) => {
  if (item.filepath) {
    // Create download link
    const link = document.createElement('a')
    link.href = publicUrl(item.url || '')
    link.download = item.filename || 'interactive.html'
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    ElMessage.success('开始下载')
  } else {
    ElMessage.warning('文件路径不可用')
  }
}
</script>

<style scoped>
.interactive-preview {
  padding: 0;
}

.preview-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.preview-header h4 {
  margin: 0;
  font-size: 14px;
  font-weight: 500;
}

.empty-state {
  padding: 40px 0;
}

.content-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.content-card {
  border-radius: 12px;
}

.content-card :deep(.el-card__body) {
  padding: 16px;
}

.content-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.content-type {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--ui-secondary);
  font-weight: 500;
}

.type-icon {
  font-size: 18px;
}

.content-info {
  margin-bottom: 12px;
}

.content-title {
  margin: 0 0 4px 0;
  font-size: 15px;
  color: #333;
}

.content-desc {
  margin: 0;
  font-size: 13px;
  color: #666;
  line-height: 1.5;
}

.content-actions {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.ppt-integration {
  margin-top: 8px;
}

.integration-methods {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.dialog-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}

.preview-frame-container {
  width: 100%;
  height: 70vh;
  background: #f5f5f5;
  border-radius: 8px;
  overflow: hidden;
}

.preview-frame {
  width: 100%;
  height: 100%;
  border: none;
}
</style>
