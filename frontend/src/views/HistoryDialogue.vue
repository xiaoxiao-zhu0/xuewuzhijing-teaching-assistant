<template>
  <div class="history-dialogue">
    <el-card class="card">
      <div class="card-header">
        <h2>历史对话</h2>
      </div>
      
      <el-table :data="dialogueList" style="width: 100%">
        <el-table-column prop="id" label="ID" width="80"></el-table-column>
        <el-table-column prop="topic" label="对话主题"></el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="180"></el-table-column>
        <el-table-column prop="messageCount" label="消息数" width="100"></el-table-column>
        <el-table-column prop="hasCourseware" label="是否生成课件" width="120">
          <template #default="{ row }">
            <el-tag :type="row.hasCourseware ? 'success' : 'info'">
              {{ row.hasCourseware ? '是' : '否' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="300">
          <template #default="{ row }">
            <div class="action-buttons">
              <el-button size="small" type="primary" @click="viewDialogue(row.id)">
                查看
              </el-button>
              <el-button size="small" type="warning" @click="reExport(row.id)">
                重导出
              </el-button>
              <el-button size="small" type="danger" @click="deleteDialogue(row.id)">
                删除
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
      
      <!-- 查看对话详情对话框 -->
      <el-dialog
        title="对话详情"
        v-model="viewDialogVisible"
        width="600px"
      >
        <div v-if="currentDialogue" class="dialogue-detail">
          <div v-for="(message, index) in currentDialogue.messages" :key="index" :class="['message', message.sender]">
            <Avatar :sender="message.sender" size="small" show-label />
            <div class="message-content">
              <div class="message-text">{{ message.text }}</div>
            </div>
          </div>
        </div>
        <template #footer>
          <div class="dialog-footer">
            <el-button @click="viewDialogVisible = false">关闭</el-button>
          </div>
        </template>
      </el-dialog>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import Avatar from '../components/Avatar.vue'

const dialogueList = ref([])
const viewDialogVisible = ref(false)
const currentDialogue = ref(null)

/** 将后端列表项映射为表格行（后端：id, session_id, title, created_at） */
const mapDialogueRow = (d) => ({
  id: d.id,
  topic: d.title || d.session_id || `会话 ${d.id}`,
  createTime: d.created_at || '—',
  messageCount: d.message_count ?? 0,
  hasCourseware: Boolean(d.has_courseware),
})

const fetchDialogueList = async () => {
  try {
    const response = await axios.get('/api/dialogue/list')
    if (response.data.code === 0) {
      const rows = response.data.data || []
      dialogueList.value = rows.map(mapDialogueRow)
    }
  } catch (error) {
    console.error('获取对话列表失败:', error)
    // 使用模拟数据
    dialogueList.value = [
      {
        id: 1,
        topic: '如何提高英语口语水平',
        createTime: '2026-04-01 10:00:00',
        messageCount: 10,
        hasCourseware: true
      },
      {
        id: 2,
        topic: '数学公式推导',
        createTime: '2026-04-02 14:30:00',
        messageCount: 15,
        hasCourseware: true
      },
      {
        id: 3,
        topic: '物理实验指导',
        createTime: '2026-04-03 09:15:00',
        messageCount: 8,
        hasCourseware: false
      }
    ]
  }
}

const viewDialogue = async (id) => {
  try {
    const response = await axios.get(`/api/dialogue/detail/${id}`)
    if (response.data.code === 0) {
      const raw = response.data.data
      currentDialogue.value = {
        messages: (raw.messages || []).map((m) => ({
          sender: m.role === 'assistant' ? 'ai' : 'user',
          text: m.content || '',
        })),
      }
      viewDialogVisible.value = true
    }
  } catch (error) {
    console.error('获取对话详情失败:', error)
    // 使用模拟数据
    currentDialogue.value = {
      messages: [
        {
          sender: 'user',
          text: '如何提高英语口语水平？'
        },
        {
          sender: 'ai',
          text: '提高英语口语的方法包括：1. 每天练习口语；2. 观看英语电影；3. 参加英语角；4. 找语言伙伴。'
        },
        {
          sender: 'user',
          text: '有什么具体的练习方法吗？'
        },
        {
          sender: 'ai',
          text: '可以尝试每天朗读英语文章，模仿native speaker的发音，使用英语进行日常对话等。'
        }
      ]
    }
    viewDialogVisible.value = true
  }
}

const reExport = async (id) => {
  try {
    // 模拟重导出
    setTimeout(() => {
      console.log('重导出成功！')
    }, 1000)
  } catch (error) {
    console.error('重导出失败:', error)
  }
}

const deleteDialogue = async (id) => {
  try {
    const response = await axios.delete(`/api/dialogue/delete/${id}`)
    if (response.data.code === 0) {
      console.log('删除成功')
      fetchDialogueList()
    }
  } catch (error) {
    console.error('删除失败:', error)
  }
}

onMounted(() => {
  fetchDialogueList()
})
</script>

<style scoped>
.history-dialogue {
  height: 100%;
  background:
    linear-gradient(135deg, #ffffff 0%, #f0f9ff 100%);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.dialogue-detail {
  max-height: 500px;
  overflow-y: auto;
  padding: 20px;
  border: 1px solid #e8e8e8;
  border-radius: 8px;
}

.message {
  display: flex;
  gap: 12px;
  margin-bottom: 15px;
  max-width: 80%;
}

.message.user {
  flex-direction: row-reverse;
  margin-left: auto;
}

.message.ai {
  margin-right: auto;
}

.message-content {
  padding: 14px 16px;
  border-radius: 0 20px 20px 20px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.94), rgba(244, 248, 255, 0.94));
  border: 1px solid rgba(23, 63, 116, 0.2);
  box-shadow: 0 12px 30px rgba(18, 56, 109, 0.06);
}

.message.user .message-content {
  border-radius: 20px 0 20px 20px;
  background: linear-gradient(135deg, rgba(18, 169, 125, 0.1), rgba(18, 169, 125, 0.05));
  border: 1px solid rgba(18, 169, 125, 0.14);
}



.message-text {
  font-size: 14px;
  line-height: 1.5;
}

.dialog-footer {
  width: 100%;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>