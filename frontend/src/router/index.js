import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../stores/user'

const routes = [
    {
        path: '/login',
        component: () => import('../views/Login.vue'),
        meta: { public: true }
    },
    {
        path: '/dashboard',
        component: () => import('../views/Workspace.vue'),
        meta: { requiresAuth: true }
    },
    {
        path: '/ai-dialogue',
        component: () => import('../views/Chat.vue'),
        meta: { requiresAuth: true }
    },
    {
        path: '/simulate-class',
        component: () => import('../views/SimulateClass.vue'),
        meta: { requiresAuth: true }
    },
    {
        path: '/virtual-lab',
        component: () => import('../views/VirtualLab.vue'),
        meta: { requiresAuth: true }
    },
    {
        path: '/knowledge-base',
        component: () => import('../views/Files.vue'),
        meta: { requiresAuth: true, noGuest: true }
    },
    {
        path: '/history-dialogue',
        component: () => import('../views/HistoryDialogueRevamp.vue'),
        meta: { requiresAuth: true, noGuest: true }
    },
    {
        path: '/',
        redirect: '/dashboard'
    }
]

const router = createRouter({
    history: createWebHistory(),
    routes
})

// 路由守卫
router.beforeEach((to, from, next) => {
    const userStore = useUserStore()

    // 初始化认证状态
    userStore.initAuth()

    // 检查登录状态（包括游客）
    const isAuthenticated = userStore.isLoggedIn
    const isGuest = userStore.isGuestUser

    // 如果访问登录页且已登录，跳转到首页
    if (to.path === '/login' && isAuthenticated && !isGuest) {
        next('/dashboard')
        return
    }

    // 如果页面需要登录但未登录
    if (to.meta.requiresAuth && !isAuthenticated) {
        next('/login')
        return
    }

    // 如果页面禁止游客访问，跳转到登录页并携带重定向参数
    if (to.meta.noGuest && isGuest) {
        next({
            path: '/login',
            query: {
                redirect: to.fullPath,
                guestRestricted: 'true'
            }
        })
        return
    }

    next()
})

export default router
