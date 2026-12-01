<template>
  <div id="app">
    <router-view v-if="isAuthPage" />
    <el-container v-else class="layout">
      <button v-if="isMobile && !isCollapse" class="nav-backdrop" aria-label="关闭导航" @click="isCollapse = true" />
      <el-aside :width="isCollapse ? '0px' : '232px'" :class="{ collapsed: isCollapse }" class="sidebar">
        <div class="logo" :class="{ 'collapsed': isCollapse }">
          <el-icon v-if="!isCollapse" class="brand-icon"><Collection /></el-icon>
          <h1 v-if="!isCollapse">学无止境</h1>
          <div v-else class="logo-collapsed">学</div>
        </div>
        <button v-if="!isCollapse" type="button" class="sidebar-new-chat" @click="newConversation">
          <el-icon><EditPen /></el-icon><span>新对话</span>
        </button>
        <el-menu :default-active="$route.path" router class="menu" :collapse="isCollapse">
          <el-menu-item index="/dashboard">
            <el-icon><PieChart /></el-icon>
            <template #title>
              <span v-if="!isCollapse">工作台</span>
            </template>
          </el-menu-item>
          <el-menu-item index="/ai-dialogue">
            <el-icon><ChatDotRound /></el-icon>
            <template #title>
              <span v-if="!isCollapse">AI 对话</span>
            </template>
          </el-menu-item>
          <el-menu-item index="/simulate-class">
            <el-icon><Monitor /></el-icon>
            <template #title>
              <span v-if="!isCollapse">模拟课堂</span>
            </template>
          </el-menu-item>
          <el-menu-item index="/virtual-lab">
            <el-icon><Cpu /></el-icon>
            <template #title>
              <span v-if="!isCollapse">互动实验</span>
            </template>
          </el-menu-item>
          <el-menu-item index="/knowledge-base" v-if="!userStore.isGuestUser">
            <el-icon><Folder /></el-icon>
            <template #title>
              <span v-if="!isCollapse">文件与课件</span>
            </template>
          </el-menu-item>
          <el-menu-item index="/history-dialogue" v-if="!userStore.isGuestUser">
            <el-icon><Clock /></el-icon>
            <template #title>
              <span v-if="!isCollapse">历史对话</span>
            </template>
          </el-menu-item>
        </el-menu>
        <div v-if="!isCollapse" class="sidebar-account">
          <el-dropdown trigger="click" placement="top-start" @command="handleUserCommand">
            <button class="account-button" type="button" aria-label="账户菜单">
              <el-avatar :size="30">{{ userStore.username?.slice(0, 1) || '学' }}</el-avatar>
              <span class="account-name">{{ userStore.username || '游客' }}</span>
              <el-icon><ArrowDown /></el-icon>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="model">模型与运行</el-dropdown-item>
                <el-dropdown-item v-if="userStore.isGuestUser" command="login">登录账号</el-dropdown-item>
                <el-dropdown-item command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-aside>

      <el-container :class="{ 'sidebar-collapsed': isCollapse }" class="main-container" :style="{ marginLeft: isCollapse ? '0px' : '232px' }">
        <el-header class="workspace-header">
          <div class="header-left">
            <el-button text class="collapse-btn" :aria-label="isCollapse ? '打开导航' : '关闭导航'" :aria-expanded="!isCollapse" @click="toggleCollapse">
              <el-icon v-if="isCollapse"><Expand /></el-icon>
              <el-icon v-else><Fold /></el-icon>
            </el-button>
            <div>
              <h2 class="page-title">{{ pageTitle }}</h2>
            </div>
          </div>
          <button v-if="isCollapse" class="header-new-chat" type="button" aria-label="新对话" title="新对话" @click="newConversation"><el-icon><EditPen /></el-icon></button>
        </el-header>
        <el-main class="main-content" :class="{ 'scrollable': isScrollablePage, 'chat-content': route.path === '/ai-dialogue' }">
          <router-view v-slot="{ Component }"><component :is="Component" :key="route.fullPath" ref="currentView" /></router-view>
        </el-main>
      </el-container>
    </el-container>
    <ModelConnection v-model="modelVisible" />
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { PieChart, ChatDotRound, Monitor, Folder, Clock, Fold, Expand, Cpu, ArrowDown, Collection, EditPen } from '@element-plus/icons-vue'
import { useUserStore } from './stores/user'
import ModelConnection from './components/ModelConnection.vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const modelVisible = ref(false)
const isMobile = ref(window.innerWidth < 900)
const isCollapse = ref(isMobile.value)
const resizeNavigation = () => {
  const mobile = window.innerWidth < 900
  if (mobile !== isMobile.value) isCollapse.value = mobile
  isMobile.value = mobile
}
const closeNavigation = event => { if (event.key === 'Escape' && isMobile.value) isCollapse.value = true }
watch(() => route.path, () => { if (isMobile.value) isCollapse.value = true })
const isAuthPage = computed(() => route.path === '/login')
const isScrollablePage = computed(() => {
  const scrollableRoutes = ['/dashboard', '/simulate-class', '/virtual-lab', '/knowledge-base']
  return scrollableRoutes.includes(route.path)
})
const currentView = ref(null)
const newConversation = async () => {
  if (route.path !== '/ai-dialogue') {
    await router.push('/ai-dialogue')
    await nextTick()
  }
  await currentView.value?.startNewConversation?.()
}

const titleMap = {
  '/dashboard': '工作台',
  '/ai-dialogue': 'AI 对话',
  '/simulate-class': '模拟课堂',
  '/virtual-lab': '互动实验',
  '/knowledge-base': '文件与课件',
  '/history-dialogue': '历史对话'
}

const pageTitle = computed(() => titleMap[route.path] || '学无止境')

const toggleCollapse = () => {
  isCollapse.value = !isCollapse.value
}

const handleUserCommand = (command) => {
  switch (command) {
    case 'model':
      modelVisible.value = true
      break
    case 'login':
      router.push('/login')
      break
    case 'logout':
      userStore.logout()
      ElMessage.success('已退出登录')
      router.push('/login')
      break
  }
}

onMounted(() => {
  window.addEventListener('resize', resizeNavigation)
  window.addEventListener('keydown', closeNavigation)
  userStore.initAuth()
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeNavigation)
  window.removeEventListener('keydown', closeNavigation)
})
</script>

<style src="./styles/workspace.css"></style>
