<template>
  <div class="card">
    <div class="card-header" style="display:flex;justify-content:space-between;align-items:center">
      <span>🤖 智能助手</span>
      <button class="btn btn-outline btn-sm" @click="showConfig = !showConfig">⚙️ 配置</button>
    </div>

    <!-- LLM 配置 -->
    <div v-if="showConfig" style="background:var(--bg);border-radius:8px;padding:12px;margin-bottom:12px">
      <div style="font-size:0.82rem;color:var(--text-muted);margin-bottom:10px">
        配置 LLM（存于浏览器本地，不填则用服务器环境变量）
      </div>
      <div class="form-group" style="margin-bottom:8px">
        <label style="font-size:0.8rem">API Key</label>
        <input v-model="config.apiKey" type="password" class="input" placeholder="sk-..." />
      </div>
      <div class="form-group" style="margin-bottom:8px">
        <label style="font-size:0.8rem">接口地址（可选）</label>
        <input v-model="config.baseUrl" class="input" placeholder="https://api.openai.com/v1" />
      </div>
      <div class="form-group" style="margin-bottom:10px">
        <label style="font-size:0.8rem">模型名（可选）</label>
        <input v-model="config.model" class="input" placeholder="gpt-4o-mini / deepseek-chat" />
      </div>
      <div style="display:flex;gap:8px">
        <button class="btn btn-primary btn-sm" @click="saveConfig">保存</button>
        <button class="btn btn-outline btn-sm" @click="clearConfig">清除</button>
      </div>
      <div v-if="configMsg" style="font-size:0.78rem;color:var(--primary-light);margin-top:8px">{{ configMsg }}</div>
    </div>

    <p style="color:var(--text-muted);font-size:0.85rem;margin-bottom:12px;line-height:1.5">
      用自然语言检索、管理索引、发起分析。<br />
      示例：「找有人站在门口的画面」「现在有哪些文件」「帮我索引」「查询索引状态」。
    </p>

    <div class="chat-log" style="max-height:440px;overflow:auto;display:flex;flex-direction:column;gap:12px;margin-bottom:12px">
      <div v-if="history.length === 0 && !loading" class="empty-state" style="padding:24px">
        <div class="icon">💬</div>
        <p style="font-size:0.85rem">问我任何关于本项目的问题</p>
      </div>

      <div v-for="(m, i) in history" :key="i" style="display:flex" :style="m.role === 'user' ? 'justify-content:flex-end' : 'justify-content:flex-start'">
        <div style="max-width:86%">
          <div v-if="m.role === 'user'" class="chat-bubble" style="background:var(--primary);color:#fff;border-radius:14px 14px 4px 14px;padding:10px 14px;font-size:0.9rem">
            {{ m.content }}
          </div>
          <div v-else class="chat-bubble" style="background:var(--bg);border:1px solid var(--border);border-radius:14px 14px 14px 4px;padding:10px 14px;font-size:0.9rem">
            <span v-if="m.llmUsed" style="display:block;font-size:0.72rem;color:var(--primary-light);margin-bottom:4px">🤖 AI 回答</span>
            <span v-else style="display:block;font-size:0.72rem;color:var(--text-muted);margin-bottom:4px">⚡ 快速路径（直连功能）</span>
            <div style="white-space:pre-wrap">{{ m.content }}</div>
          </div>

          <!-- 工具调用摘要 -->
          <div v-if="m.toolCalls && m.toolCalls.length" style="margin-top:6px;display:flex;flex-direction:column;gap:4px">
            <div v-for="(tc, j) in m.toolCalls" :key="j" style="font-size:0.78rem;color:var(--text-muted);background:var(--bg-dark);border-radius:8px;padding:6px 10px">
              🔧 {{ tc.tool }} — {{ toolSummary(tc) }}
            </div>
          </div>
        </div>
      </div>

      <div v-if="loading" style="display:flex;align-items:center;gap:8px;color:var(--text-muted);font-size:0.85rem">
        <span class="spinner" style="width:16px;height:16px"></span> 正在思考…
      </div>
    </div>

    <div style="display:flex;gap:8px">
      <input v-model="message" class="input" placeholder="例如：找红色的杯子" @keyup.enter="send" :disabled="loading" />
      <button class="btn btn-primary" @click="send" :disabled="loading || !message.trim()">发送</button>
    </div>
    <div v-if="error" class="toast toast-error" style="position:static;margin-top:10px">{{ error }}</div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { agentApi, getLlmConfig, saveLlmConfig } from '../api/agent'

const props = defineProps({
  projectId: { type: [String, Number], required: true }
})

const message = ref('')
const loading = ref(false)
const error = ref('')
const history = ref([])
const showConfig = ref(false)
const configMsg = ref('')
const config = ref(getLlmConfig())

function saveConfig() {
  saveLlmConfig(config.value)
  configMsg.value = '已保存到浏览器本地'
  showConfig.value = false
}

function clearConfig() {
  config.value = {}
  saveLlmConfig({})
  configMsg.value = '已清除'
}

function toolSummary(tc) {
  const r = tc.result || {}
  if (!r.ok && r.error) return r.error
  switch (tc.tool) {
    case 'search_text':
      return r.message || `检索到 ${r.count ?? 0} 条结果`
    case 'list_files':
      return `共 ${r.count ?? 0} 个文件`
    case 'index_status':
      return `已索引 ${r.indexed_files ?? 0} / ${r.total_files ?? 0}，区域 ${r.regions ?? 0}`
    case 'run_index':
      return r.message || `索引已启动 #${r.job_id}`
    case 'analyze_traffic':
    case 'analyze_parking':
    case 'analyze_zone':
      return r.message || `分析已启动 #${r.job_id}`
    case 'get_analysis_job':
      return `任务状态：${r.job?.status ?? '未知'}`
    default:
      return JSON.stringify(r).slice(0, 80)
  }
}

async function send() {
  const text = message.value.trim()
  if (!text || loading.value) return
  history.value.push({ role: 'user', content: text })
  message.value = ''
  loading.value = true
  error.value = ''
  try {
    const res = await agentApi.chat(props.projectId, text, config.value)
    history.value.push({
      role: 'assistant',
      content: res.data.answer || '（无回答）',
      toolCalls: res.data.tool_calls || [],
      llmUsed: !!res.data.llm_used
    })
  } catch (e) {
    error.value = e.response?.data?.detail || e.message || '请求失败'
  } finally {
    loading.value = false
  }
}
</script>
