// Credentials for API calls live in tab storage. Images/downloads use the
// HttpOnly session cookie; long-lived bearer tokens never belong in URLs.
export const publishIdentity = () => {
  const epoch = crypto.randomUUID()
  localStorage.setItem('authEpoch', epoch)
  sessionStorage.setItem('authEpoch', epoch)
}

const identityChanged = () => !!sessionStorage.getItem('token') &&
  sessionStorage.getItem('authEpoch') !== localStorage.getItem('authEpoch')

const expireOtherTab = () => {
  sessionStorage.removeItem('token')
  sessionStorage.removeItem('userInfo')
  sessionStorage.removeItem('isGuest')
  window.location.replace('/login?identityChanged=1')
}

export const assertCurrentIdentity = () => {
  if (identityChanged()) { expireOtherTab(); throw new Error('其他标签页已切换账号，请重新登录') }
}
window.addEventListener('storage', event => { if (event.key === 'authEpoch' && identityChanged()) expireOtherTab() })
window.addEventListener('focus', () => { if (identityChanged()) expireOtherTab() })

export const authHeaders = () => {
  assertCurrentIdentity()
  const token = window.sessionStorage.getItem('token') || ''
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export const sessionUrl = value => {
  assertCurrentIdentity()
  if (!value) return ''
  const url = new URL(value, window.location.origin)
  url.searchParams.delete('token')
  url.searchParams.delete('guest_id')
  return /^https?:\/\//i.test(value) ? url.toString() : `${url.pathname}${url.search}${url.hash}`
}
