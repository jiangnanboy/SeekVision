<template>
  <div class="app-layout">
    <!-- Sidebar -->
    <aside class="sidebar">
      <div class="sidebar-logo">🔍 觅影</div>
      <nav class="sidebar-nav">
        <router-link to="/">📊 项目列表</router-link>
      </nav>
      <div class="sidebar-footer">
        <div>{{ auth.username }}</div>
        <a href="#" @click.prevent="doLogout">退出登录</a>
      </div>
    </aside>

    <!-- Main -->
    <main class="main-content">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:24px">
        <h2 style="font-size:1.5rem">📊 我的项目</h2>
        <button class="btn btn-primary" @click="showCreate = true">+ 新建项目</button>
      </div>

      <!-- Create dialog -->
      <div v-if="showCreate" class="card" style="margin-bottom:24px">
        <div class="card-header">新建项目</div>
        <form @submit.prevent="createProject">
          <div class="form-group">
            <label>项目名称</label>
            <input v-model="newProject.name" class="input" placeholder="例如：零售货架、安防监控" required />
          </div>
          <div class="form-group">
            <label>描述（可选）</label>
            <input v-model="newProject.description" class="input" placeholder="项目描述" />
          </div>
          <div class="grid-2">
            <div class="form-group">
              <label>存储引擎</label>
              <select v-model="newProject.store_type" class="input">
                <option value="sqlite">SQLite（默认）</option>
                <option value="chroma">ChromaDB</option>
                <option value="qdrant">Qdrant</option>
              </select>
            </div>
            <div class="form-group">
              <label>多模态模型</label>
              <select v-model="newProject.multimodal_model" class="input">
                <option value="">不使用</option>
                <option value="qwen2-vl">Qwen2-VL（本地）</option>
                <option value="gpt-4o">GPT-4o（API）</option>
              </select>
            </div>
          </div>
          <div class="form-group">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
              <input type="checkbox" v-model="newProject.ocr_enabled" />
              启用 OCR 文字识别
            </label>
          </div>
          <div style="display:flex;gap:12px">
            <button type="submit" class="btn btn-primary" :disabled="creating">
              {{ creating ? '创建中...' : '创建' }}
            </button>
            <button type="button" class="btn btn-outline" @click="showCreate = false">取消</button>
          </div>
          <div v-if="createError" style="color:var(--danger);margin-top:10px">{{ createError }}</div>
        </form>
      </div>

      <!-- Loading -->
      <div v-if="loading" class="loading-center">
        <div class="spinner"></div>
        <span>加载中...</span>
      </div>

      <!-- Empty -->
      <div v-else-if="projects.length === 0" class="empty-state">
        <div class="icon">📁</div>
        <p>还没有项目，点击"新建项目"开始</p>
        <p style="font-size:0.85rem;color:var(--text-muted);margin-top:8px;line-height:1.7">
          创建项目后即可：上传图片/视频 → 一键索引 → 用大白话搜索 / 智能分析 / 实时监控
        </p>
      </div>

      <!-- Project grid -->
      <div v-else class="grid-3">
        <div v-for="p in projects" :key="p.id" class="card" style="cursor:pointer" @click="$router.push(`/project/${p.id}`)">
          <div style="display:flex;justify-content:space-between;align-items:start;margin-bottom:12px">
            <h3 style="font-size:1.1rem">{{ p.name }}</h3>
            <span class="badge" :class="p.indexed_count > 0 ? 'badge-success' : 'badge-warning'">
              {{ p.indexed_count > 0 ? '已索引' : '待索引' }}
            </span>
          </div>
          <p style="color:var(--text-muted);font-size:0.9rem;margin-bottom:14px">
            {{ p.description || '无描述' }}
          </p>
          <div style="display:flex;gap:16px;font-size:0.82rem;color:var(--text-muted)">
            <span>📄 {{ p.file_count }} 文件</span>
            <span>✅ {{ p.indexed_count }} 已索引</span>
          </div>
          <div style="display:flex;gap:8px;margin-top:10px">
            <span class="badge badge-info">{{ p.store_type }}</span>
            <span v-if="p.ocr_enabled" class="badge badge-info">OCR</span>
            <span v-if="p.multimodal_model" class="badge badge-info">{{ p.multimodal_model }}</span>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import api from '../api'

const router = useRouter()
const auth = useAuthStore()

const projects = ref([])
const loading = ref(true)
const showCreate = ref(false)
const creating = ref(false)
const createError = ref('')

const newProject = ref({
  name: '',
  description: '',
  store_type: 'sqlite',
  ocr_enabled: false,
  multimodal_model: ''
})

async function loadProjects() {
  loading.value = true
  try {
    const res = await api.get('/projects/')
    projects.value = res.data
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

async function createProject() {
  creating.value = true
  createError.value = ''
  try {
    await api.post('/projects/', newProject.value)
    showCreate.value = false
    newProject.value = { name: '', description: '', store_type: 'sqlite', ocr_enabled: false, multimodal_model: '' }
    await loadProjects()
  } catch (e) {
    createError.value = e.response?.data?.detail || '创建失败'
  } finally {
    creating.value = false
  }
}

function doLogout() {
  auth.logout()
  router.push('/login')
}

onMounted(loadProjects)
</script>
