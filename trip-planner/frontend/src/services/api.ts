import axios from 'axios'
import type { TripFormData, TripPlanResponse } from '@/types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/trip'

// 与门户登录共用的令牌（门户 /api/auth/login 签发后存入 localStorage）
const getToken = (): string => localStorage.getItem('nl2sql_token') || ''

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000, // 2分钟超时
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器：带上登录令牌
apiClient.interceptors.request.use(
  (config) => {
    const token = getToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    console.log('发送请求:', config.method?.toUpperCase(), config.url)
    return config
  },
  (error) => {
    console.error('请求错误:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器：401 → 回登录页
apiClient.interceptors.response.use(
  (response) => {
    console.log('收到响应:', response.status, response.config.url)
    return response
  },
  (error) => {
    console.error('响应错误:', error.response?.status, error.message)
    if (error.response?.status === 401) {
      localStorage.removeItem('nl2sql_token')
      window.location.href = '/'
    }
    return Promise.reject(error)
  }
)

/**
 * 生成旅行计划
 */
export async function generateTripPlan(formData: TripFormData): Promise<TripPlanResponse> {
  try {
    const response = await apiClient.post<TripPlanResponse>('/api/trip/plan', formData)
    return response.data
  } catch (error: any) {
    console.error('生成旅行计划失败:', error)
    throw new Error(error.response?.data?.detail || error.message || '生成旅行计划失败')
  }
}

/**
 * 健康检查
 */
export async function healthCheck(): Promise<any> {
  try {
    const response = await apiClient.get('/health')
    return response.data
  } catch (error: any) {
    console.error('健康检查失败:', error)
    throw new Error(error.message || '健康检查失败')
  }
}

export interface RoutePlan {
  distance: number
  duration: number
  route_type: string
  description: string
  polyline?: number[][]
}

/**
 * 规划两点之间的真实路线（高德步行 / 驾车 / 公交）
 * origin_address / destination_address 可传地址文本或 "lng,lat" 坐标串
 */
export async function planRoute(payload: {
  origin_address: string
  destination_address: string
  origin_city?: string
  destination_city?: string
  route_type?: string
}): Promise<RoutePlan | null> {
  try {
    const response = await apiClient.post<{ success: boolean; data?: RoutePlan }>('/api/map/route', payload)
    return response.data?.success ? response.data.data || null : null
  } catch (error) {
    console.warn('路线规划失败:', error)
    return null
  }
}

/**
 * 局部单日修订（仅修改指定天，保留其余天数不动）
 */
export async function patchTripDay(
  plan: any,
  dayIndex: number,
  instruction: string
): Promise<TripPlanResponse> {
  const response = await apiClient.post<TripPlanResponse>('/api/trip/patch', {
    plan,
    day_index: dayIndex,
    instruction,
  })
  return response.data
}

/**
 * 导出标准日历 (.ics) 或 Markdown 文档
 */
export async function exportTripFile(plan: any, format: 'ics' | 'markdown'): Promise<Blob> {
  const response = await apiClient.post(`/api/trip/export/${format}`, { plan }, {
    responseType: 'blob',
  })
  return response.data
}

/**
 * 云端行程持久化与只读分享
 */
export async function saveCloudTrip(payload: {
  trip_id?: string
  title?: string
  plan: any
  request?: any
  note?: string
}) {
  const response = await apiClient.post('/api/trip/trips', payload)
  return response.data
}

export async function listCloudTrips() {
  const response = await apiClient.get('/api/trip/trips')
  return response.data
}

export async function createTripShare(tripId: string) {
  const response = await apiClient.post(`/api/trip/trips/${encodeURIComponent(tripId)}/share`)
  return response.data
}

/**
 * 生成免 Key 高德地图一键导航 URI
 */
export function buildAmapNavUrl(name: string, lng?: number, lat?: number): string {
  if (lng == null || lat == null) return ''
  return `https://uri.amap.com/marker?position=${lng},${lat}&name=${encodeURIComponent(name || '目的地')}&coordinate=gaode&callnative=1`
}

export default apiClient

