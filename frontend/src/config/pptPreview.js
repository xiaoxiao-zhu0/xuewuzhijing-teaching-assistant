import axios from 'axios'
import { API_BASE, publicUrl } from './api'
import { sessionUrl } from './session'

export async function loadPptImages(coursewareId, isCurrent, updateStatus) {
  updateStatus('loading', '图片预览正在排队…')
  try {
    const response = await axios.post(
      `${API_BASE}/ppt/preview/${encodeURIComponent(coursewareId)}/task`,
      { force: false },
      { timeout: 15000 }
    )
    if (!isCurrent()) return
    if (response.data.code !== 0) throw new Error(response.data.message || '图片预览提交失败')
    let result = response.data.data
    let taskId = result.task_id
    while (taskId && isCurrent()) {
      await new Promise(resolve => setTimeout(resolve, 1500))
      if (!isCurrent()) return
      const { data } = await axios.get(`${API_BASE}/task/${encodeURIComponent(taskId)}`, { timeout: 15000 })
      if (!isCurrent()) return
      if (data.code !== 0) throw new Error(data.message || '图片预览状态读取失败')
      const task = data.data
      if (task.status === 'running') updateStatus('loading', '正在转换图片预览…')
      if (task.status === 'failed') throw new Error(task.result?.message || '图片预览转换失败')
      if (task.status === 'completed') {
        result = task.result
        taskId = null
      }
    }
    if (!isCurrent()) return
    if (!result?.images?.length) throw new Error('未收到预览图片')
    const images = result.images.map(path => publicUrl(sessionUrl(path)))
    updateStatus('ready', '')
    return images
  } catch (error) {
    if (!isCurrent()) return
    const reason = error.response?.data?.detail || error.message || '图片预览暂时不可用'
    updateStatus('fallback', `${reason}。当前显示文字预览。`)
  }
}
