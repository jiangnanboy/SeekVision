<template>
  <div class="app-layout">
    <!-- Sidebar -->
    <aside class="sidebar">
      <div class="sidebar-logo">🔍 觅影</div>
      <nav class="sidebar-nav">
        <router-link to="/">📊 项目列表</router-link>
        <router-link :to="`/project/${projectId}`">📁 {{ project?.name || '项目详情' }}</router-link>
      </nav>
      <div class="sidebar-footer">
        <div>{{ auth.username }}</div>
        <a href="#" @click.prevent="doLogout">退出登录</a>
      </div>
    </aside>

    <!-- Main -->
    <main class="main-content" v-if="project">
      <!-- Header -->
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:24px">
        <div>
          <h2 style="font-size:1.5rem">{{ project.name }}</h2>
          <p style="color:var(--text-muted);font-size:0.9rem">{{ project.description || '无描述' }}</p>
        </div>
        <button class="btn btn-danger btn-sm" @click="deleteProject">🗑 删除项目</button>
      </div>

      <!-- Status bar -->
      <div style="display:flex;gap:16px;margin-bottom:24px;flex-wrap:wrap">
        <div class="card" style="padding:12px 18px">
          <span class="badge badge-info">📄 {{ status.total_files }} 文件</span>
        </div>
        <div class="card" style="padding:12px 18px">
          <span class="badge" :class="status.indexed_files > 0 ? 'badge-success' : 'badge-warning'">
            ✅ {{ status.indexed_files }} 已索引
          </span>
        </div>
        <div class="card" style="padding:12px 18px">
          <span class="badge badge-info">🎯 {{ status.rag.regions }} 检测区域</span>
        </div>
        <div class="card" style="padding:12px 18px">
          <span class="badge badge-info">⚡ {{ status.rag.backend }}</span>
        </div>
      </div>

      <!-- Tabs -->
      <div class="tabs">
        <button class="tab" :class="{ active: tab === 'upload' }" @click="tab = 'upload'">📤 上传文件</button>
        <button class="tab" :class="{ active: tab === 'index' }" @click="tab = 'index'">⚙️ 索引管理</button>
        <button class="tab" :class="{ active: tab === 'search' }" @click="tab = 'search'">🔍 搜索</button>
      </div>

      <!-- UPLOAD TAB -->
      <div v-if="tab === 'upload'" class="card">
        <div class="card-header">📤 上传文件</div>
        <div
          class="upload-zone"
          :class="{ 'drag-over': dragOver }"
          @dragover.prevent="dragOver = true"
          @dragleave="dragOver = false"
          @drop.prevent="handleDrop"
          @click="$refs.fileInput.click()"
        >
          <div class="icon">📁</div>
          <p>拖拽文件到此处，或点击选择</p>
          <p style="font-size:0.85rem;color:var(--text-muted)">支持 JPG / PNG / WebP / BMP / MP4 / AVI / MOV / MKV</p>
        </div>
        <input ref="fileInput" type="file" multiple accept=".jpg,.jpeg,.png,.webp,.bmp,.mp4,.avi,.mov,.mkv"
               style="display:none" @change="handleFileSelect" />

        <div v-if="selectedFiles.length > 0" style="margin-top:16px">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
            <span>{{ selectedFiles.length }} 个文件待上传</span>
            <button class="btn btn-primary btn-sm" @click="uploadFiles" :disabled="uploading">
              <span v-if="uploading" class="spinner" style="width:16px;height:16px"></span>
              <span v-else>开始上传</span>
            </button>
          </div>
          <div class="file-list">
            <div v-for="(f, i) in selectedFiles" :key="i" class="file-item">
              <span>{{ f.name }} <span style="color:var(--text-muted);font-size:0.82rem">({{ formatSize(f.size) }})</span></span>
              <button class="btn btn-outline btn-sm" @click="selectedFiles.splice(i,1)">✕</button>
            </div>
          </div>
        </div>

        <div v-if="uploadMsg" :class="`toast toast-${uploadMsgType}`" style="position:static;margin-top:12px">
          {{ uploadMsg }}
        </div>
      </div>

      <!-- INDEX TAB -->
      <div v-if="tab === 'index'" class="card">
        <div class="card-header">⚙️ 索引管理</div>

        <div style="display:flex;gap:12px;margin-bottom:20px;flex-wrap:wrap">
          <button class="btn btn-primary" @click="runIndex" :disabled="indexing">
            <span v-if="indexing" class="spinner" style="width:16px;height:16px"></span>
            <span v-else>🚀 执行索引</span>
          </button>
          <button class="btn btn-outline" @click="refreshStatus">🔄 刷新状态</button>
          <button class="btn btn-danger btn-sm" @click="clearIndex">🗑 清空索引</button>
        </div>

        <div v-if="indexMsg" :class="`toast toast-${indexMsgType}`" style="position:static;margin-bottom:14px">
          {{ indexMsg }}
        </div>

        <!-- File list -->
        <div v-if="files.length > 0">
          <h4 style="margin-bottom:10px">文件列表</h4>
          <div class="file-list">
            <div v-for="f in files" :key="f.id" class="file-item">
              <span>
                {{ f.filename }}
                <span class="badge" :class="f.indexed ? 'badge-success' : 'badge-warning'" style="margin-left:8px">
                  {{ f.indexed ? '已索引' : '待索引' }}
                </span>
              </span>
              <button class="btn btn-outline btn-sm" @click="deleteFile(f.id)">✕</button>
            </div>
          </div>
        </div>
        <div v-else class="empty-state">
          <p>暂无文件，请先上传</p>
        </div>
      </div>

      <!-- SEARCH TAB -->
      <div v-if="tab === 'search'">
        <!-- Text search -->
        <div class="card" style="margin-bottom:20px">
          <div class="card-header">🔍 文本搜索</div>
          <div class="search-bar">
            <input v-model="searchText" class="input" placeholder="输入搜索内容，如：find person near door" @keyup.enter="doSearch" />
            <div style="display:flex;gap:8px;align-items:center">
              <label style="display:flex;align-items:center;gap:6px;white-space:nowrap;font-size:0.9rem;color:var(--text-muted);cursor:pointer">
                <input type="checkbox" v-model="searchUnderstand" /> AI 理解
              </label>
              <select v-model="searchTopK" class="input" style="width:80px">
                <option :value="5">5</option>
                <option :value="10">10</option>
                <option :value="20">20</option>
              </select>
              <button class="btn btn-primary" @click="doSearch" :disabled="searching">
                <span v-if="searching" class="spinner" style="width:16px;height:16px"></span>
                <span v-else>搜索</span>
              </button>
            </div>
          </div>
        </div>

        <!-- Reference image search -->
        <div class="card" style="margin-bottom:20px">
          <div class="card-header">🖼️ 图片参考搜索</div>
          <div style="display:flex;gap:12px;align-items:center">
            <input ref="refInput" type="file" accept=".jpg,.jpeg,.png,.webp,.bmp" style="display:none" @change="handleRefSelect" />
            <button class="btn btn-outline" @click="$refs.refInput.click()">
              {{ refFile ? refFile.name : '选择参考图片...' }}
            </button>
            <button class="btn btn-primary" @click="doRefSearch" :disabled="searching || !refFile">
              <span v-if="searching" class="spinner" style="width:16px;height:16px"></span>
              <span v-else>以图搜图</span>
            </button>
          </div>
        </div>

        <!-- Search results -->
        <div v-if="searching" class="loading-center">
          <div class="spinner"></div>
          <span>搜索中...</span>
        </div>

        <div v-else-if="searchResults.length > 0">
          <h3 style="margin-bottom:16px">
            搜索结果
            <span style="font-weight:400;color:var(--text-muted);font-size:0.9rem">
              （共 {{ searchResults.length }} 条）
            </span>
          </h3>
          <div class="result-grid">
            <div v-for="(r, i) in searchResults" :key="i" class="result-card">
              <img :src="r.annotated_image || getThumbUrl(r.image_path)" :alt="r.filename" />
              <div class="result-info">
                <div style="display:flex;justify-content:space-between;align-items:center">
                  <span class="score" :class="r.score > 0.7 ? 'score-high' : r.score > 0.4 ? 'score-mid' : 'score-low'">
                    {{ (r.score * 100).toFixed(1) }}%
                  </span>
                  <span class="badge badge-info">{{ r.label }}</span>
                </div>
                <div style="font-size:0.82rem;color:var(--text-muted);margin-top:6px">{{ r.filename }}</div>
                <div v-if="r.ocr_text" style="font-size:0.8rem;color:var(--primary-light);margin-top:4px">
                  OCR: {{ r.ocr_text.substring(0, 50) }}
                </div>
              </div>
            </div>
          </div>
        </div>

        <div v-else-if="searchDone" class="empty-state">
          <div class="icon">🔍</div>
          <p>未找到匹配结果</p>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import api from '../api'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const projectId = computed(() => route.params.id)
const project = ref(null)
const tab = ref('upload')

// Status
const status = ref({
  total_files: 0,
  indexed_files: 0,
  unindexed_files: 0,
  rag: { regions: 0, backend: '', ocr: false, multimodal: '' }
})

// Upload
const dragOver = ref(false)
const selectedFiles = ref([])
const uploading = ref(false)
const uploadMsg = ref('')
const uploadMsgType = ref('success')

// Files
const files = ref([])

// Index
const indexing = ref(false)
const indexMsg = ref('')
const indexMsgType = ref('success')

// Search
const searchText = ref('')
const searchUnderstand = ref(false)
const searchTopK = ref(10)
const searching = ref(false)
const searchDone = ref(false)
const searchResults = ref([])
const refFile = ref(null)

// --- Load ---
async function loadProject() {
  try {
    const res = await api.get(`/projects/${projectId.value}`)
    project.value = res.data
  } catch (e) {
    router.push('/')
  }
}

async function refreshStatus() {
  try {
    const res = await api.get(`/projects/${projectId.value}/index/status`)
    status.value = res.data
  } catch (e) { console.error(e) }
}

async function loadFiles() {
  try {
    const res = await api.get(`/projects/${projectId.value}/files/`)
    files.value = res.data
  } catch (e) { console.error(e) }
}

// --- Upload ---
function handleDrop(e) {
  dragOver.value = false
  const dt = e.dataTransfer
  if (dt?.files) {
    for (const f of dt.files) selectedFiles.value.push(f)
  }
}

function handleFileSelect(e) {
  for (const f of e.target.files) selectedFiles.value.push(f)
  e.target.value = ''
}

async function uploadFiles() {
  if (selectedFiles.value.length === 0) return
  uploading.value = true
  uploadMsg.value = ''
  try {
    const form = new FormData()
    for (const f of selectedFiles.value) form.append('files', f)
    const res = await api.post(`/projects/${projectId.value}/files/upload`, form)
    uploadMsg.value = `成功上传 ${res.data.count} 个文件`
    uploadMsgType.value = 'success'
    selectedFiles.value = []
    await refreshStatus()
    await loadFiles()
  } catch (e) {
    uploadMsg.value = e.response?.data?.detail || '上传失败'
    uploadMsgType.value = 'error'
  } finally {
    uploading.value = false
  }
}

// --- Index ---
async function runIndex() {
  indexing.value = true
  indexMsg.value = ''
  try {
    const res = await api.post(`/projects/${projectId.value}/index/run`)
    indexMsg.value = `索引完成：${res.data.indexed_count} 个文件，共 ${res.data.total_indexed_regions} 个区域`
    indexMsgType.value = 'success'
    await refreshStatus()
    await loadFiles()
  } catch (e) {
    indexMsg.value = e.response?.data?.detail || '索引失败'
    indexMsgType.value = 'error'
  } finally {
    indexing.value = false
  }
}

async function clearIndex() {
  if (!confirm('确定清空所有索引数据？')) return
  try {
    await api.delete(`/projects/${projectId.value}/index/clear`)
    await refreshStatus()
    await loadFiles()
  } catch (e) {
    alert('清空失败: ' + (e.response?.data?.detail || e.message))
  }
}

// --- Search ---
async function doSearch() {
  if (!searchText.value.trim()) return
  searching.value = true
  searchDone.value = false
  searchResults.value = []
  try {
    const form = new FormData()
    form.append('text', searchText.value)
    form.append('top_k', searchTopK.value)
    form.append('understand', searchUnderstand.value)
    const res = await api.post(`/projects/${projectId.value}/search/text`, form)
    searchResults.value = res.data.results || []
    searchDone.value = true
  } catch (e) {
    alert('搜索失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    searching.value = false
  }
}

function handleRefSelect(e) {
  if (e.target.files.length > 0) refFile.value = e.target.files[0]
  e.target.value = ''
}

async function doRefSearch() {
  if (!refFile.value) return
  searching.value = true
  searchDone.value = false
  searchResults.value = []
  try {
    const form = new FormData()
    form.append('file', refFile.value)
    form.append('top_k', searchTopK.value)
    const res = await api.post(`/projects/${projectId.value}/search/reference`, form)
    searchResults.value = res.data.results || []
    searchDone.value = true
  } catch (e) {
    alert('搜索失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    searching.value = false
  }
}

function getThumbUrl(path) {
  if (!path) return ''
  const parts = path.replace(/\\/g, '/').split('/')
  const idx = parts.indexOf('uploads')
  if (idx >= 0) {
    // Check if inside a project dir
    if (parts[idx + 1] && /^\d+$/.test(parts[idx + 1])) {
      return '/uploads/' + parts.slice(idx + 1).join('/')
    }
  }
  return ''
}

// --- Delete ---
async function deleteFile(fileId) {
  try {
    await api.delete(`/projects/${projectId.value}/files/${fileId}`)
    await loadFiles()
    await refreshStatus()
  } catch (e) {
    alert('删除失败')
  }
}

async function deleteProject() {
  if (!confirm(`确定删除项目"${project.value.name}"？此操作不可恢复！`)) return
  try {
    await api.delete(`/projects/${projectId.value}`)
    router.push('/')
  } catch (e) {
    alert('删除失败')
  }
}

function doLogout() {
  auth.logout()
  router.push('/login')
}

function formatSize(bytes) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let i = 0
  let size = bytes
  while (size >= 1024 && i < units.length - 1) { size /= 1024; i++ }
  return size.toFixed(1) + ' ' + units[i]
}

onMounted(async () => {
  await loadProject()
  await refreshStatus()
  await loadFiles()
})
</script>
