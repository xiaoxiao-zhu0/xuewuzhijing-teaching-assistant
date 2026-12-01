const trimTrailingSlash = value => (value || '').replace(/\/+$/, '')

export const API_ORIGIN = trimTrailingSlash(import.meta.env.VITE_API_BASE_URL || '')
export const API_BASE = `${API_ORIGIN}/api`

export const publicUrl = path => {
  if (!path) return ''
  if (/^https?:\/\//i.test(path)) return path
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${API_ORIGIN}${normalizedPath}`
}
