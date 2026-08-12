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
