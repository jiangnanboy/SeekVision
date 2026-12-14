import api from './index'

// LLM 连接信息存于浏览器 localStorage（不进后端数据库，不跨用户泄露）
const CONFIG_KEY = 'videorag_llm_config'

export function getLlmConfig() {
  try {
    return JSON.parse(localStorage.getItem(CONFIG_KEY) || '{}')
  } catch (e) {
    return {}
  }
}

export function saveLlmConfig(config) {
  localStorage.setItem(CONFIG_KEY, JSON.stringify(config || {}))
}

export const agentApi = {
  chat: (projectId, message, llmConfig = {}) => api.post(`/projects/${projectId}/agent/chat`, {
    message,
    llm_api_key: llmConfig.apiKey || '',
    llm_base_url: llmConfig.baseUrl || '',
    llm_model: llmConfig.model || ''
  })
}
