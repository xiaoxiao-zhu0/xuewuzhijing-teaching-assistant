import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const backendOrigin = env.VITE_BACKEND_ORIGIN || 'http://localhost:8004'

  return {
    plugins: [vue()],
    build: {
      rollupOptions: {
        output: {
          manualChunks(id) {
            if (!id.includes('node_modules')) return
            if (id.includes('echarts') || id.includes('zrender')) return 'charts'
            if (id.includes('element-plus') || id.includes('@element-plus')) return 'element'
          }
        }
      }
    },
    server: {
      host: '127.0.0.1',
      proxy: {
        '/health': { target: backendOrigin, changeOrigin: true },
        '/ready': { target: backendOrigin, changeOrigin: true },
        '/api': {
          target: backendOrigin,
          changeOrigin: true
        },
        '/interactive': {
          target: backendOrigin,
          changeOrigin: true
        }
      }
    },
    preview: {
      host: '127.0.0.1',
      proxy: {
        '/health': { target: backendOrigin, changeOrigin: true },
        '/ready': { target: backendOrigin, changeOrigin: true },
        '/api': {
          target: backendOrigin,
          changeOrigin: true
        },
        '/interactive': {
          target: backendOrigin,
          changeOrigin: true
        }
      }
    }
  }
})
