<template>
  <div class="login-page">
    <div class="login-container">
      <div class="login-header">
        <h1>学无止境</h1>
        <p>让教学想法，在这里继续。</p>
      </div>

      <!-- 游客受限提示 -->
      <el-alert
        v-if="isGuestRestricted"
        title="游客无法访问此功能"
        type="warning"
        :closable="false"
        class="guest-restricted-alert"
      >
        <template #default>
          <p>文件管理和历史对话功能需要登录后才能使用</p>
          <p>请登录已有账号或注册新账号</p>
        </template>
      </el-alert>

      <el-alert v-if="$route.query.identityChanged" title="其他标签页已切换账号，本页已停止使用旧身份。请重新登录。" type="info" :closable="false" show-icon />
      <el-tabs v-model="activeTab" class="login-tabs">
        <el-tab-pane label="登录" name="login">
          <el-form :model="loginForm" :rules="loginRules" ref="loginFormRef" class="login-form">
            <el-form-item prop="username">
              <el-input
                v-model="loginForm.username"
                placeholder="用户名或邮箱"
                autocomplete="username"
                name="username"
                prefix-icon="User"
                size="large"
                clearable
              />
            </el-form-item>
            <el-form-item prop="password">
              <el-input
                v-model="loginForm.password"
                type="password"
                placeholder="密码"
                autocomplete="current-password"
                name="password"
                prefix-icon="Lock"
                size="large"
                show-password
                @keyup.enter="handleLogin"
              />
            </el-form-item>
            <el-form-item>
              <div class="login-options">
                <span class="session-hint">会话保留在当前标签页</span>
                <button type="button" class="text-link forgot-link" @click="showForgotPassword">忘记密码？</button>
              </div>
            </el-form-item>
            <el-form-item>
              <el-button
                type="primary"
                size="large"
                class="login-btn"
                :loading="loading"
                @click="handleLogin"
              >
                登录
              </el-button>
            </el-form-item>
            <el-alert v-if="authError" :title="authError" type="error" :closable="false" show-icon class="auth-error" />
            <p class="account-hint">请使用注册时的用户名或邮箱登录，昵称不能用于登录。</p>
          </el-form>
        </el-tab-pane>

        <el-tab-pane label="注册" name="register">
          <el-form :model="registerForm" :rules="registerRules" ref="registerFormRef" class="login-form">
            <el-form-item prop="username">
              <el-input
                v-model="registerForm.username"
                placeholder="用户名（3-20位字母数字下划线）"
                autocomplete="username"
                prefix-icon="User"
                size="large"
                clearable
              />
            </el-form-item>
            <el-form-item prop="email">
              <el-input
                v-model="registerForm.email"
                placeholder="邮箱（选填，也可用于登录）"
                autocomplete="email"
                prefix-icon="Message"
                size="large"
                clearable
              />
            </el-form-item>
            <el-form-item prop="nickname">
              <el-input
                v-model="registerForm.nickname"
                placeholder="昵称（选填，显示名称）"
                prefix-icon="Avatar"
                size="large"
                clearable
              />
            </el-form-item>
            <el-form-item prop="password">
              <el-input
                v-model="registerForm.password"
                type="password"
                placeholder="密码（8-128位）"
                autocomplete="new-password"
                prefix-icon="Lock"
                size="large"
                show-password
              />
            </el-form-item>
            <el-form-item prop="confirmPassword">
              <el-input
                v-model="registerForm.confirmPassword"
                type="password"
                placeholder="确认密码"
                autocomplete="new-password"
                prefix-icon="Lock"
                size="large"
                show-password
                @keyup.enter="handleRegister"
              />
            </el-form-item>
            <el-form-item prop="agreeTerms">
              <el-checkbox v-model="registerForm.agreeTerms">
                我已阅读
                <button type="button" class="text-link inline-link" @click.stop="showTerms">演示说明</button>
                和
                <button type="button" class="text-link inline-link" @click.stop="showPrivacy">数据说明</button>
              </el-checkbox>
            </el-form-item>
            <el-form-item>
              <el-button
                type="primary"
                size="large"
                class="login-btn"
                :loading="loading"
                @click="handleRegister"
              >
                注册
              </el-button>
            </el-form-item>
            <el-alert v-if="registerError" :title="registerError" type="error" :closable="false" show-icon class="auth-error" />
            <p class="account-hint">注册成功后自动登录。</p>
          </el-form>
        </el-tab-pane>
      </el-tabs>

      <div class="guest-login" v-if="!isGuestRestricted">
        <el-divider>
          <span class="divider-text">或者</span>
        </el-divider>
        <el-button
          type="info"
          plain
          size="large"
          class="guest-btn"
          @click="handleGuestLogin"
        >
          <el-icon><User-Filled /></el-icon>
          游客登录
        </el-button>
        <p class="guest-tip">先体验对话备课和互动实验。登录账号后可管理文件、回顾历史。</p>
      </div>

      <!-- 返回按钮（当游客被限制时显示） -->
      <div class="back-actions" v-if="isGuestRestricted">
        <el-divider>
          <span class="divider-text">或者</span>
        </el-divider>
        <el-button
          type="info"
          plain
          size="large"
          class="back-btn"
          @click="goBack"
        >
          <el-icon><Arrow-Left /></el-icon>
          返回继续浏览
        </el-button>
      </div>
    </div>

    <div class="login-footer">
      <p>学无止境 · 教学工作空间</p>
    </div>
    <el-dialog v-model="infoVisible" :title="infoTitle" width="500px"><p class="account-info">{{ infoText }}</p><template #footer><el-button @click="infoVisible = false">知道了</el-button></template></el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock, UserFilled, ArrowLeft, Message, Avatar } from '@element-plus/icons-vue'
import { useUserStore } from '../stores/user'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const loading = ref(false)
const activeTab = ref('login')
const loginFormRef = ref(null)
const registerFormRef = ref(null)
const authError = ref('')
const registerError = ref('')
const infoVisible = ref(false), infoTitle = ref(''), infoText = ref('')
const showInfo = (title, text) => { infoTitle.value = title; infoText.value = text; infoVisible.value = true }

// 判断是否是游客被限制访问
const isGuestRestricted = computed(() => {
  return route.query.guestRestricted === 'true'
})

// 获取重定向地址
const redirectPath = computed(() => {
  return route.query.redirect || '/dashboard'
})

const loginForm = reactive({
  username: '',
  password: ''
})

const registerForm = reactive({
  username: '',
  email: '',
  nickname: '',
  password: '',
  confirmPassword: '',
  agreeTerms: false
})

const validateConfirmPassword = (rule, value, callback) => {
  if (value !== registerForm.password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const validateEmail = (rule, value, callback) => {
  if (!value) {
    callback() // Email is optional
  } else {
    const emailRegex = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/
    if (!emailRegex.test(value)) {
      callback(new Error('请输入正确的邮箱格式'))
    } else {
      callback()
    }
  }
}

const validateUsername = (rule, value, callback) => {
  const usernameRegex = /^[a-zA-Z0-9_]+$/
  if (!usernameRegex.test(value)) {
    callback(new Error('用户名只能包含字母、数字和下划线'))
  } else {
    callback()
  }
}

const loginRules = {
  username: [
    { required: true, message: '请输入用户名或邮箱', trigger: 'blur' },
    { min: 3, max: 50, message: '长度应为3-50个字符', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 1, max: 128, message: '请输入密码（最长128个字符）', trigger: 'blur' }
  ]
}

const registerRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 20, message: '用户名长度应为3-20个字符', trigger: 'blur' },
    { validator: validateUsername, trigger: 'blur' }
  ],
  email: [
    { validator: validateEmail, trigger: 'blur' }
  ],
  nickname: [
    { max: 20, message: '昵称长度不能超过20个字符', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, max: 128, message: '密码长度应为8-128个字符', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' }
  ],
  agreeTerms: [
    { required: true, message: '请确认已阅读演示与数据说明', trigger: 'change' }
  ]
}

const handleLogin = async () => {
  if (!loginFormRef.value || loading.value) return
  loginForm.username = loginForm.username.trim()
  authError.value = ''
  if (!await loginFormRef.value.validate().catch(() => false)) return
  loading.value = true
  try {
    const result = await userStore.login(loginForm.username, loginForm.password)
    if (result.success) {
      loginForm.password = ''
      ElMessage.success('登录成功')
      await router.push(redirectPath.value)
    } else {
      authError.value = result.message === '用户名或密码错误'
        ? '用户名或密码错误。请使用注册时的用户名或邮箱，并检查密码大小写。'
        : (result.message || '登录失败')
    }
  } finally {
    loading.value = false
  }
}

const handleRegister = async () => {
  if (!registerFormRef.value || loading.value) return
  registerForm.username = registerForm.username.trim()
  registerForm.email = registerForm.email.trim()
  registerError.value = ''
  if (!await registerFormRef.value.validate().catch(() => false)) return
  if (!registerForm.agreeTerms) {
    registerError.value = '请确认已阅读演示与数据说明和隐私政策'
    return
  }
  loading.value = true
  try {
    const result = await userStore.register({
      username: registerForm.username,
      password: registerForm.password,
      email: registerForm.email || undefined,
      nickname: registerForm.nickname || undefined
    })
    if (!result.success) {
      registerError.value = result.message || '注册失败'
      return
    }
    loginForm.username = result.data.username
    const loginResult = await userStore.login(result.data.username, registerForm.password)
    registerForm.password = ''
    registerForm.confirmPassword = ''
    if (loginResult.success) {
      ElMessage.success('注册成功，已登录')
      await router.push(redirectPath.value)
    } else {
      activeTab.value = 'login'
      authError.value = `账号已注册成功，请登录。${loginResult.message || ''}`
    }
  } finally {
    loading.value = false
  }
}

const showForgotPassword = () => {
  showInfo('账号帮助', '当前演示未提供邮箱找回密码。请联系演示维护者协助恢复账号，不需要向任何人发送你的密码。')
}

const showTerms = () => {
  showInfo('演示使用说明', '本系统用于教学演示与备课辅助。离线模式使用词法检索和教学模板，生成的课件、教案与引用都需要教师核对后再用于授课。')
}

const showPrivacy = () => {
  showInfo('数据说明', '账号、对话、资料和课件保存在演示运行目录，当前资料库未加密。离线模式不调用在线模型；在线模式会发送输入与历史消息，检索原文需要单独授权。导出文件和备份需要单独管理。')
}

const handleGuestLogin = async () => {
  try {
    await userStore.setGuestMode()
    ElMessage.success('游客登录成功')
    router.push('/dashboard')
  } catch {
    ElMessage.error('无法创建游客会话，请先启动后端服务')
  }
}

const goBack = () => {
  // 返回之前访问的页面或仪表盘
  router.push('/dashboard')
}

onMounted(() => {
  // 如果游客被限制，默认切换到登录标签
  if (isGuestRestricted.value) {
    activeTab.value = 'login'
  }
})
</script>

<style scoped src="../styles/login.css"></style>
