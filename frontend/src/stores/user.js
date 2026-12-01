import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'
import { API_BASE } from '../config/api'
import { publishIdentity, assertCurrentIdentity } from '../config/session'

axios.defaults.withCredentials = true
localStorage.removeItem('token')
// Preserve an existing tab's login once, then keep identity and token together.
if (sessionStorage.getItem('token') && !sessionStorage.getItem('authEpoch')) {
  sessionStorage.setItem('userInfo', localStorage.getItem('userInfo') || '{}')
  sessionStorage.setItem('isGuest', localStorage.getItem('isGuest') || 'false')
  publishIdentity()
}
localStorage.removeItem('userInfo')
localStorage.removeItem('isGuest')
axios.interceptors.request.use(config => { assertCurrentIdentity(); return config })

const readUserInfo = () => {
  try { return JSON.parse(sessionStorage.getItem('userInfo') || '{}') } catch { return {} }
}

const authErrorMessage = (error, fallback) => {
  const data = error.response?.data
  if (typeof data?.message === 'string') return data.message
  if (typeof data?.detail === 'string') return data.detail
  if (error.response?.status === 422) return '提交的信息格式不正确，请检查输入内容'
  return fallback
}

const LEGACY_SHARED_KEYS = [
  'aiDialogueDraftV2',
  'experimentHistory',
  'userMetricsV1',
  'lastCoursewareId',
  'simulateCoursewareId',
  'pendingFeedback',
  'pendingCoursewareId'
]

export const useUserStore = defineStore('user', () => {
  // State
  const token = ref(sessionStorage.getItem('token') || '')
  const userInfo = ref(readUserInfo())
  const isGuest = ref(sessionStorage.getItem('isGuest') === 'true')

  // Getters
  const isLoggedIn = computed(() => !!token.value)
  const isGuestUser = computed(() => isGuest.value)
  const isTeacher = computed(() => userInfo.value?.role === 'teacher')
  const isAdmin = computed(() => userInfo.value?.role === 'admin')
  const username = computed(() => userInfo.value?.username || (isGuest.value ? '游客' : ''))
  const nickname = computed(() => userInfo.value?.nickname || userInfo.value?.username || (isGuest.value ? '游客' : ''))
  const avatar = computed(() => userInfo.value?.avatar || '')
  const userRole = computed(() => userInfo.value?.role || 'guest')

  const clearLegacySharedState = () => {
    LEGACY_SHARED_KEYS.forEach(key => localStorage.removeItem(key))
  }

  // Actions
  const login = async (usernameOrEmail, password) => {
    try {
      const response = await axios.post(`${API_BASE}/auth/login`, {
        username: usernameOrEmail.trim(),
        password
      })
      
      if (response.data.code === 0) {
        const { token: newToken, user } = response.data.data
        clearLegacySharedState()
        token.value = newToken
        userInfo.value = user
        isGuest.value = false
        
        sessionStorage.setItem('token', newToken)
        publishIdentity()
        sessionStorage.setItem('userInfo', JSON.stringify(user))
        sessionStorage.setItem('isGuest', 'false')
        
        // 设置axios默认header
        axios.defaults.headers.common['Authorization'] = `Bearer ${newToken}`
        
        return { success: true, user }
      }
      return { success: false, message: response.data.message }
    } catch (error) {
      return { 
        success: false, 
        message: authErrorMessage(error, '登录失败，请检查网络连接')
      }
    }
  }

  const register = async (userData) => {
    try {
      const response = await axios.post(`${API_BASE}/auth/register`, userData)
      
      if (response.data.code === 0) {
        return { success: true, data: response.data.data }
      }
      return { success: false, message: response.data.message }
    } catch (error) {
      return { 
        success: false, 
        message: authErrorMessage(error, '注册失败，请检查网络连接')
      }
    }
  }

  const updateProfile = async (profileData) => {
    try {
      const response = await axios.put(`${API_BASE}/auth/me`, profileData)
      
      if (response.data.code === 0) {
        // Update local user info
        userInfo.value = { ...userInfo.value, ...response.data.data }
        sessionStorage.setItem('userInfo', JSON.stringify(userInfo.value))
        return { success: true, data: response.data.data }
      }
      return { success: false, message: response.data.message }
    } catch (error) {
      return { 
        success: false, 
        message: error.response?.data?.message || '更新失败，请检查网络连接'
      }
    }
  }

  const changePassword = async (oldPassword, newPassword) => {
    try {
      const response = await axios.post(`${API_BASE}/auth/change-password`, { old_password: oldPassword, new_password: newPassword })
      
      if (response.data.code === 0) {
        await logout()
        return { success: true }
      }
      return { success: false, message: response.data.message }
    } catch (error) {
      return { 
        success: false, 
        message: error.response?.data?.message || '密码修改失败，请检查网络连接'
      }
    }
  }

  const fetchUserInfo = async () => {
    try {
      const response = await axios.get(`${API_BASE}/auth/me`)
      
      if (response.data.code === 0) {
        userInfo.value = { ...userInfo.value, ...response.data.data }
        sessionStorage.setItem('userInfo', JSON.stringify(userInfo.value))
        return { success: true, data: response.data.data }
      }
      return { success: false, message: response.data.message }
    } catch (error) {
      return { 
        success: false, 
        message: error.response?.data?.message || '获取用户信息失败'
      }
    }
  }

  const setGuestMode = async () => {
    const response = await axios.post(`${API_BASE}/auth/guest`)
    if (response.data.code !== 0) throw new Error('游客会话创建失败')
    const data = response.data.data
    clearLegacySharedState()
    token.value = data.token
    userInfo.value = data.user
    isGuest.value = true
    sessionStorage.setItem('token', data.token)
    publishIdentity()
    sessionStorage.setItem('userInfo', JSON.stringify(data.user))
    sessionStorage.setItem('isGuest', 'true')
    localStorage.setItem('guestId', 'guest_' + crypto.randomUUID())
    axios.defaults.headers.common['Authorization'] = `Bearer ${data.token}`
  }

  const logout = () => {
    const previousToken = token.value
    clearLegacySharedState()
    token.value = ''
    userInfo.value = {}
    isGuest.value = false
    
    sessionStorage.removeItem('token')
    publishIdentity()
    sessionStorage.removeItem('userInfo')
    sessionStorage.removeItem('isGuest')
    
    delete axios.defaults.headers.common['Authorization']
    return axios.post(`${API_BASE}/auth/logout`, {}, { headers: previousToken ? { Authorization: `Bearer ${previousToken}` } : {} }).catch(() => null)
  }

  const initAuth = () => {
    assertCurrentIdentity()
    const savedToken = sessionStorage.getItem('token') || ''
    const savedIsGuest = sessionStorage.getItem('isGuest') === 'true'
    const savedUserInfo = sessionStorage.getItem('userInfo')
    
    // 重置状态
    token.value = savedToken
    isGuest.value = savedIsGuest
    
    if (savedToken) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${savedToken}`
      userInfo.value = readUserInfo()
    } else {
      token.value = ''
      isGuest.value = false
      userInfo.value = {}
      delete axios.defaults.headers.common['Authorization']
    }
  }

  return {
    token,
    userInfo,
    isGuest,
    isLoggedIn,
    isGuestUser,
    isTeacher,
    isAdmin,
    username,
    nickname,
    avatar,
    userRole,
    login,
    register,
    updateProfile,
    changePassword,
    fetchUserInfo,
    setGuestMode,
    logout,
    initAuth
  }
})
