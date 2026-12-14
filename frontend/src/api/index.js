import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000  // 2 min timeout for indexing
})

// Auto attach token
api.interceptors.request.use(config => {
  const token = localStorage.getItem('videorag_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Auto redirect on 401
api.interceptors.response.use(
  res => res,
  err => {
    if (err.response?.status === 401) {
      localStorage.removeItem('videorag_token')
      localStorage.removeItem('videorag_user')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

export default api

// 索引管理 API
export const indexApi = {
  run: (projectId) => api.post(`/projects/${projectId}/index/run`),
  job: (projectId, jobId) => api.get(`/projects/${projectId}/index/jobs/${jobId}`),
  jobs: (projectId) => api.get(`/projects/${projectId}/index/jobs`),
  clear: (projectId) => api.delete(`/projects/${projectId}/index/clear`),
  status: (projectId) => api.get(`/projects/${projectId}/index/status`),
}

// 智能分析 API
export const analyticsApi = {
  listModels: (projectId) => api.get(`/projects/${projectId}/analytics/models`),
  traffic: (projectId, payload) => api.post(`/projects/${projectId}/analytics/traffic`, payload),
  parking: (projectId, payload) => api.post(`/projects/${projectId}/analytics/parking`, payload),
  zones: (projectId, payload) => api.post(`/projects/${projectId}/analytics/zones`, payload),
  lanes: (projectId, payload) => api.post(`/projects/${projectId}/analytics/lanes`, payload),
  job: (projectId, jobId) => api.get(`/projects/${projectId}/analytics/jobs/${jobId}`),
  jobs: (projectId) => api.get(`/projects/${projectId}/analytics/jobs`),
  cancel: (projectId, jobId) => api.post(`/projects/${projectId}/analytics/jobs/${jobId}/cancel`),
  imageCount: (projectId, payload) => api.post(`/projects/${projectId}/analytics/image/count`, payload),
  imageParking: (projectId, payload) => api.post(`/projects/${projectId}/analytics/image/parking`, payload),
  imageZones: (projectId, payload) => api.post(`/projects/${projectId}/analytics/image/zones`, payload),
}

// 实时监控 API
export const monitorApi = {
  start: (projectId, payload) => api.post(`/projects/${projectId}/monitor/start`, payload),
  stop: (projectId, sessionId) => api.post(`/projects/${projectId}/monitor/${sessionId}/stop`),
  frame: (projectId, sessionId) => api.get(`/projects/${projectId}/monitor/${sessionId}/frame`, { responseType: 'blob' }),
  stats: (projectId, sessionId) => api.get(`/projects/${projectId}/monitor/${sessionId}/stats`),
  list: (projectId) => api.get(`/projects/${projectId}/monitor`),
}
