import axios from 'axios'
import type { ApiResponse } from './types'

export const TOKEN_KEY = 'token'
export const USER_KEY = 'user'

export const client = axios.create({
  baseURL: '/api/v1',
  timeout: 180000,
})

client.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

client.interceptors.response.use(
  (resp) => resp,
  (error) => {
    const status = error.response?.status
    if (status === 401 && !window.location.pathname.startsWith('/login')) {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
      window.location.href = '/login'
    }
    return Promise.reject(error)
  },
)

/** 统一解包 ApiResponse：code 非 0 抛 Error(message) */
export async function request<T>(
  url: string,
  options: {
    method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
    params?: Record<string, any>
    data?: any
  } = {},
): Promise<T> {
  const { method = 'GET', params, data } = options
  const resp = await client.request<ApiResponse<T>>({ url, method, params, data })
  const body = resp.data
  if (body.code !== 0) {
    throw new Error(body.message || '请求失败')
  }
  return body.data
}

/** 携带鉴权头下载文件（如 CSV 报表导出） */
export async function downloadFile(
  url: string,
  params: Record<string, any> = {},
  filename = 'export.csv',
): Promise<void> {
  const resp = await client.request<Blob>({
    url,
    method: 'GET',
    params,
    responseType: 'blob',
  })
  const blobUrl = window.URL.createObjectURL(resp.data)
  const link = document.createElement('a')
  link.href = blobUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(blobUrl)
}
