import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '../router'

const api = axios.create({
  baseURL: '/api',
  timeout: 0
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const status = err.response?.status
    const detail = err.response?.data?.detail || err.message || '请求失败'
    if (status === 401) {
      localStorage.clear()
      ElMessage.error(detail)
      router.push('/login')
    } else {
      ElMessage.error(detail)
    }
    return Promise.reject(err)
  }
)

export async function streamPost(path, body, onEvent, { signal, quiet = false } = {}) {
  const token = localStorage.getItem('token')
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  const isForm = body instanceof FormData
  if (!isForm) headers['Content-Type'] = 'application/json'

  const resp = await fetch(`/api${path}`, {
    method: 'POST',
    signal,
    headers,
    body: isForm ? body : JSON.stringify(body)
  })

  if (resp.status === 401) {
    localStorage.clear()
    ElMessage.error('登录已过期，请重新登录')
    router.push('/login')
    throw new Error('Unauthorized')
  }
  if (!resp.ok) {
    let detail = `请求失败 (${resp.status})`
    try {
      const errJson = await resp.json()
      if (errJson.detail) detail = errJson.detail
    } catch {}
    if (!quiet) ElMessage.error(detail)
    throw new Error(detail)
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split('\n\n')
    buffer = parts.pop() || ''
    for (const part of parts) {
      const line = part.split('\n').find((l) => l.startsWith('data: '))
      if (!line) continue
      const event = JSON.parse(line.slice(6))
      onEvent(event)
    }
  }
}

export default api
