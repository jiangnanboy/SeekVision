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

      <div v-if="pageMsg" :class="`toast toast-${pageMsgType}`" style="position:static;margin-bottom:16px">
        {{ pageMsg }}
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
        <button class="tab" :class="{ active: tab === 'analytics' }" @click="tab = 'analytics'">📊 智能分析</button>
        <button class="tab" :class="{ active: tab === 'monitor' }" @click="tab = 'monitor'">📡 实时监控</button>
        <button class="tab" :class="{ active: tab === 'assistant' }" @click="tab = 'assistant'">🤖 智能助手</button>
      </div>

      <!-- ASSISTANT TAB -->
      <div v-if="tab === 'assistant'" style="margin-bottom:24px">
        <AgentAssistant :project-id="projectId" />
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
          <div v-if="uploading" style="margin-bottom:12px">
            <div style="height:8px;background:var(--bg-input);border-radius:4px;overflow:hidden">
              <div :style="{width: uploadProgress + '%'}" style="height:100%;background:var(--primary);transition:width 0.2s"></div>
            </div>
            <span style="font-size:0.82rem;color:var(--text-muted)">上传中 {{ uploadProgress }}%</span>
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

        <!-- 索引进度 -->
        <div v-if="indexJob && indexJob.status === 'running'" style="background:var(--bg);padding:14px;border-radius:8px;margin-bottom:14px">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
            <span style="font-size:0.9rem">⏳ {{ indexJob.message }}</span>
            <span style="font-size:0.85rem;color:var(--text-muted)">{{ indexJob.processed || 0 }}/{{ indexJob.total || 0 }}</span>
          </div>
          <div style="height:8px;background:var(--bg-input);border-radius:4px;overflow:hidden">
            <div :style="{width: indexPercent + '%'}" style="height:100%;background:var(--primary);transition:width 0.3s"></div>
          </div>
          <div v-if="indexJob.errors && indexJob.errors.length" style="margin-top:10px;font-size:0.82rem;color:var(--warning)">
            有 {{ indexJob.errors.length }} 个文件索引失败，完成后可刷新查看状态
          </div>
        </div>

        <!-- File list -->
        <div v-if="files.length > 0">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
            <h4 style="margin:0">文件列表</h4>
            <span style="font-size:0.82rem;color:var(--text-muted)">共 {{ files.length }} 个</span>
          </div>
          <div class="file-list">
            <div v-for="f in pagedFiles" :key="f.id" class="file-item">
              <span>
                {{ f.filename }}
                <span class="badge badge-info" style="margin-left:8px">{{ f.file_type === 'video' ? '🎬 视频' : '🖼 图片' }}</span>
                <span class="badge" :class="f.indexed ? 'badge-success' : 'badge-warning'" style="margin-left:8px">
                  {{ f.indexed ? '已索引' : '待索引' }}
                </span>
                <span v-if="f.missing" class="badge badge-danger" style="margin-left:8px">文件缺失</span>
              </span>
              <button class="btn btn-outline btn-sm" @click="deleteFile(f.id)">✕</button>
            </div>
          </div>
          <div v-if="totalFilePages > 1" style="display:flex;gap:8px;align-items:center;margin-top:12px">
            <button class="btn btn-outline btn-sm" :disabled="filePage <= 1" @click="filePage--">上一页</button>
            <span style="font-size:0.85rem;color:var(--text-muted)">{{ filePage }} / {{ totalFilePages }}</span>
            <button class="btn btn-outline btn-sm" :disabled="filePage >= totalFilePages" @click="filePage++">下一页</button>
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
            <img v-if="refPreviewUrl" :src="refPreviewUrl" style="width:56px;height:42px;object-fit:cover;border-radius:6px;border:1px solid var(--border)" />
          </div>
        </div>

        <!-- Search history -->
        <div class="card" style="margin-bottom:20px">
          <div class="card-header" style="display:flex;justify-content:space-between;align-items:center">
            <span>🕘 搜索历史</span>
            <button class="btn btn-outline btn-sm" @click="loadSearchHistory">🔄 刷新</button>
          </div>
          <div v-if="searchHistory.length === 0" style="color:var(--text-muted);font-size:0.85rem">暂无搜索记录</div>
          <div v-else class="file-list" style="max-height:160px">
            <div v-for="h in searchHistory" :key="h.id" class="file-item" style="cursor:pointer" @click="useHistory(h)">
              <span style="font-size:0.85rem">
                {{ h.query_text || '(图片搜索)' }}
                <span class="badge badge-info" style="margin-left:8px">{{ h.query_type === 'reference' ? '以图搜图' : '文本' }}</span>
              </span>
              <span style="font-size:0.8rem;color:var(--text-muted)">{{ h.result_count }} 条 · {{ formatTime(h.created_at) }}</span>
            </div>
          </div>
        </div>

        <div v-if="searchMsg" :class="`toast toast-${searchMsgType}`" style="position:static;margin-bottom:14px">
          {{ searchMsg }}
        </div>

        <!-- Search results -->
        <div v-if="searching" class="loading-center" style="flex-direction:column;gap:12px">
          <div style="display:flex;align-items:center;gap:8px">
            <div class="spinner"></div>
            <span>搜索中...</span>
          </div>
          <button class="btn btn-outline btn-sm" @click="stopSearch">⏹ 停止</button>
        </div>

        <div v-else-if="searchResults.length > 0">
          <h3 style="margin-bottom:16px">
            搜索结果
            <span style="font-weight:400;color:var(--text-muted);font-size:0.9rem">
              （共 {{ searchResults.length }} 条）
            </span>
          </h3>
          <div class="result-grid">
            <ResultCard v-for="(r, i) in searchResults" :key="i" :result="r" />
          </div>
        </div>

        <div v-else-if="searchDone" class="empty-state">
          <div class="icon">🔍</div>
          <p>未找到匹配结果</p>
        </div>
      </div>

      <!-- ANALYTICS TAB -->
      <div v-if="tab === 'analytics'">
        <!-- 引擎状态 -->
        <div v-if="analytics.engineOk === false" class="card" style="margin-bottom:20px;border-left:4px solid var(--danger)">
          <div class="card-header">⚠️ 分析引擎未就绪</div>
          <p style="color:var(--text-muted);font-size:0.9rem;line-height:1.6">
            {{ analytics.engineErr }}
          </p>
          <p style="font-size:0.85rem;color:var(--text-muted);margin-top:8px">
            安装依赖：<code>pip install opencv-python==5.0.0.93</code>，
            导出模型：<code>cd backend && python -m analytics.export_models</code>，然后重启后端。
          </p>
        </div>

        <div class="card" style="margin-bottom:20px">
          <div class="card-header">📊 智能分析（交通计数 / 停车监控 / 安全区告警）</div>

          <!-- 视频选择 -->
          <div style="margin-bottom:14px">
            <label style="font-size:0.9rem;color:var(--text-muted)">选择视频</label>
            <select v-model="analytics.videoFileId" class="input" style="margin-top:6px">
              <option :value="null" disabled>请选择已上传的视频…</option>
              <option v-for="f in videoFiles" :key="f.id" :value="f.id">{{ f.filename }}</option>
            </select>
            <span v-if="videoFiles.length === 0" style="color:var(--text-muted);font-size:0.85rem;margin-left:8px">
              尚无视频，请先在「上传文件」中上传
            </span>
          </div>

          <!-- 分析类型 -->
          <div style="display:flex;gap:10px;margin-bottom:14px;flex-wrap:wrap">
            <button class="btn" :class="analytics.kind === 'traffic' ? 'btn-primary' : 'btn-outline'" @click="analytics.kind = 'traffic'">🚗 交通计数</button>
            <button class="btn" :class="analytics.kind === 'lanes' ? 'btn-primary' : 'btn-outline'" @click="analytics.kind = 'lanes'">🛣️ 车道计数</button>
            <button class="btn" :class="analytics.kind === 'parking' ? 'btn-primary' : 'btn-outline'" @click="analytics.kind = 'parking'">🅿️ 停车监控</button>
            <button class="btn" :class="analytics.kind === 'zone' ? 'btn-primary' : 'btn-outline'" @click="analytics.kind = 'zone'">🚧 安全区告警</button>
          </div>

          <!-- 通用参数 -->
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;margin-bottom:14px">
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">imgsz</label>
              <select v-model="analytics.imgsz" class="input">
                <option :value="640">640</option>
                <option :value="960">960</option>
              </select>
            </div>
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">conf</label>
              <input v-model.number="analytics.conf" type="number" step="0.05" class="input" />
            </div>
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">最长秒数</label>
              <input v-model.number="analytics.maxSeconds" type="number" class="input" placeholder="全部" />
            </div>
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">帧间隔</label>
              <input v-model.number="analytics.every" type="number" min="1" class="input" />
            </div>
          </div>

          <!-- 类型专属配置 -->
          <div v-if="analytics.kind === 'traffic'" style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">计数线（归一化坐标 0~1，JSON）</label>
            <textarea v-model="analytics.trafficLines" rows="5" class="input" style="font-family:monospace;font-size:0.85rem"></textarea>
            <label style="display:flex;align-items:center;gap:6px;margin-top:8px;font-size:0.85rem;color:var(--text-muted);cursor:pointer">
              <input type="checkbox" v-model="analytics.align" /> 相机漂移校正（ORB+单应）
            </label>
          </div>

          <div v-if="analytics.kind === 'lanes'" style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">车道区域（归一化坐标 0~1，JSON，可画多个）</label>
            <textarea v-model="analytics.laneZones" rows="4" class="input" style="font-family:monospace;font-size:0.85rem" placeholder='留空 = 尚未画车道'></textarea>
          </div>

          <div v-if="analytics.kind === 'parking'" style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">停车区域（可选，留空则统计整个画面）</label>
            <textarea v-model="analytics.parkingAreas" rows="5" class="input" style="font-family:monospace;font-size:0.85rem" placeholder='留空 = 统计整个画面的停车/移动'></textarea>
          </div>

          <div v-if="analytics.kind === 'zone'" style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">警戒区域（归一化坐标 0~1，JSON）</label>
            <textarea v-model="analytics.zoneZones" rows="4" class="input" style="font-family:monospace;font-size:0.85rem"></textarea>
            <div style="margin-top:8px">
              <label style="font-size:0.85rem;color:var(--text-muted)">驻留告警阈值（秒）</label>
              <input v-model.number="analytics.dwellS" type="number" step="0.1" class="input" style="width:140px" />
            </div>
          </div>

          <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
            <button class="btn btn-outline" @click="openDraw('analyticsVideo')">🎨 绘制线/区域</button>
            <button class="btn btn-primary" @click="startAnalysis" :disabled="analytics.submitting || !analytics.videoFileId">
              <span v-if="analytics.submitting" class="spinner" style="width:16px;height:16px"></span>
              <span v-else>▶ 开始分析</span>
            </button>
            <span v-if="analytics.msg" :class="`toast toast-${analytics.msgType}`" style="position:static">{{ analytics.msg }}</span>
          </div>
        </div>

        <!-- 当前任务结果 -->
        <div v-if="analytics.currentJob" class="card">
          <div class="card-header">📄 结果：{{ kindLabel(analytics.currentJob.kind) }}
            <span class="badge" :class="analytics.currentJob.status === 'done' ? 'badge-success' : analytics.currentJob.status === 'error' ? 'badge-danger' : 'badge-warning'">
              {{ analytics.currentJob.status }}
            </span>
          </div>

          <div v-if="analytics.currentJob.status === 'running' || analytics.currentJob.status === 'cancelling'" style="padding:24px 0">
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px;flex-wrap:wrap">
              <div class="spinner"></div>
              <span>分析中，请稍候…（CPU 逐帧推理）已运行 {{ analytics.currentJob.elapsed || 0 }} 秒</span>
              <button class="btn btn-danger btn-sm" @click="cancelAnalysis" :disabled="analytics.currentJob.status === 'cancelling'">
                {{ analytics.currentJob.status === 'cancelling' ? '停止中…' : '⏹ 停止' }}
              </button>
            </div>
            <div v-if="jobPercent > 0" style="height:8px;background:var(--bg-input);border-radius:4px;overflow:hidden;margin-bottom:8px">
              <div :style="{width: jobPercent + '%'}" style="height:100%;background:var(--primary);transition:width 0.3s"></div>
            </div>
            <span style="font-size:0.82rem;color:var(--text-muted)">
              {{ analytics.currentJob.progress?.processed || 0 }} / {{ analytics.currentJob.progress?.total || '?' }} 帧
            </span>
          </div>

          <div v-else-if="analytics.currentJob.status === 'cancelled'">
            <p style="color:var(--warning)">⏹ 分析已停止（任务已取消）</p>
          </div>

          <div v-else-if="analytics.currentJob.status === 'error'">
            <p style="color:var(--danger)">分析失败：{{ analytics.currentJob.error }}</p>
          </div>

          <div v-else-if="analytics.currentJob.result">
            <div v-if="jobHeadline" style="background:var(--bg);border-radius:8px;padding:14px 16px;margin-bottom:16px;font-size:0.95rem;font-weight:600;border-left:4px solid var(--primary)">
              {{ jobHeadline }}
            </div>
            <div v-if="analytics.currentJob.result.outputs.video_url" style="margin-bottom:16px">
              <label style="font-size:0.9rem;color:var(--text-muted)">标注视频</label>
              <video :src="authUrl(analytics.currentJob.result.outputs.video_url)" controls style="width:100%;max-height:420px;border-radius:8px;margin-top:6px"></video>
            </div>
            <div v-if="analytics.currentJob.result.outputs.chart_url" style="margin-bottom:16px">
              <label style="font-size:0.9rem;color:var(--text-muted)">占用曲线</label>
              <img :src="authUrl(analytics.currentJob.result.outputs.chart_url)" style="width:100%;border-radius:8px;margin-top:6px" />
            </div>
            <div v-if="analytics.currentJob.result.outputs.csv_url" style="margin-bottom:16px">
              <a :href="authUrl(analytics.currentJob.result.outputs.csv_url)" target="_blank" class="btn btn-outline btn-sm">⬇ 下载事件 CSV</a>
            </div>
            <div v-if="analytics.currentJob.result.outputs.snapshots?.length" style="margin-bottom:16px">
              <label style="font-size:0.9rem;color:var(--text-muted)">告警快照</label>
              <div class="result-grid" style="margin-top:6px">
                <img v-for="(s, i) in analytics.currentJob.result.outputs.snapshots" :key="i" :src="authUrl(s)" style="width:100%;border-radius:6px" />
              </div>
            </div>

            <!-- 事件表 -->
            <div v-if="jobEventRows.length">
              <label style="font-size:0.9rem;color:var(--text-muted)">事件日志（{{ jobEventRows.length }}）</label>
              <div style="overflow:auto;max-height:280px;margin-top:6px">
                <table class="events-table">
                  <thead><tr><th v-for="h in jobEventHeaders" :key="h">{{ h }}</th></tr></thead>
                  <tbody>
                    <tr v-for="(row, i) in jobEventRows" :key="i">
                      <td v-for="(cell, j) in row" :key="j">{{ cell }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <!-- 摘要 -->
            <div v-if="jobSummaryRows.length" style="margin-top:14px">
              <label style="font-size:0.9rem;color:var(--text-muted)">统计摘要</label>
              <table class="events-table" style="margin-top:6px">
                <thead><tr><th>计数线/区域</th><th>结果</th></tr></thead>
                <tbody>
                  <tr v-for="(row, i) in jobSummaryRows" :key="i"><td>{{ row.label }}</td><td>{{ row.value }}</td></tr>
                </tbody>
              </table>
            </div>
            <div v-if="jobStatsRows.length" style="margin-top:14px">
              <label style="font-size:0.9rem;color:var(--text-muted)">统计</label>
              <table class="events-table" style="margin-top:6px">
                <tbody>
                  <tr v-for="(row, i) in jobStatsRows" :key="i"><td>{{ row.label }}</td><td>{{ row.value }}</td></tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
        <!-- 单图分析 -->
        <div class="card" style="margin-bottom:20px">
          <div class="card-header">🖼️ 单图分析（分区计数 / 停车 / 区域人员）</div>

          <div style="margin-bottom:14px">
            <label style="font-size:0.9rem;color:var(--text-muted)">选择图片</label>
            <select v-model="analytics.imageFileId" class="input" style="margin-top:6px">
              <option :value="null" disabled>请选择已上传的图片…</option>
              <option v-for="f in imageFiles" :key="f.id" :value="f.id">{{ f.filename }}</option>
            </select>
            <span v-if="imageFiles.length === 0" style="color:var(--text-muted);font-size:0.85rem;margin-left:8px">
              尚无图片，请先在「上传文件」中上传
            </span>
          </div>

          <div style="display:flex;gap:10px;margin-bottom:14px;flex-wrap:wrap">
            <button class="btn" :class="analytics.imageKind === 'count' ? 'btn-primary' : 'btn-outline'" @click="analytics.imageKind = 'count'">🔢 分区计数</button>
            <button class="btn" :class="analytics.imageKind === 'parking' ? 'btn-primary' : 'btn-outline'" @click="analytics.imageKind = 'parking'">🅿️ 停车计数</button>
            <button class="btn" :class="analytics.imageKind === 'zone' ? 'btn-primary' : 'btn-outline'" @click="analytics.imageKind = 'zone'">🚧 区域人员</button>
          </div>

          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;margin-bottom:14px">
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">imgsz</label>
              <select v-model="analytics.imageImgsz" class="input">
                <option :value="640">640</option>
                <option :value="960">960</option>
              </select>
            </div>
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">conf</label>
              <input v-model.number="analytics.imageConf" type="number" step="0.05" class="input" />
            </div>
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">tiles（如 2x3）</label>
              <input v-model="analytics.imageTiles" class="input" placeholder="留空=单次推理" />
            </div>
          </div>

          <div v-if="analytics.imageKind !== 'zone'" style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">分区（归一化坐标 0~1，JSON）</label>
            <textarea v-model="analytics.imageAreas" rows="4" class="input" style="font-family:monospace;font-size:0.85rem"></textarea>
          </div>
          <div v-else style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">警戒区（归一化坐标 0~1，JSON）</label>
            <textarea v-model="analytics.imageZones" rows="4" class="input" style="font-family:monospace;font-size:0.85rem"></textarea>
          </div>

          <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
            <button class="btn btn-outline" @click="openDraw('analyticsImage')">🎨 绘制区域</button>
            <button class="btn btn-primary" @click="runImageAnalysis" :disabled="analytics.imageSubmitting || !analytics.imageFileId">
              <span v-if="analytics.imageSubmitting" class="spinner" style="width:16px;height:16px"></span>
              <span v-else>▶ 开始分析</span>
            </button>
            <span v-if="analytics.imageMsg" :class="`toast toast-${analytics.imageMsgType}`" style="position:static">{{ analytics.imageMsg }}</span>
          </div>

          <div v-if="analytics.imageResult" style="margin-top:16px">
            <img v-if="analytics.imageResult.image_url" :src="authUrl(analytics.imageResult.image_url)" style="width:100%;border-radius:8px" />
            <div v-if="imageResultRows.length" style="margin-top:12px">
              <table class="events-table">
                <thead><tr><th>区域</th><th>结果</th></tr></thead>
                <tbody>
                  <tr v-for="(row, i) in imageResultRows" :key="i"><td>{{ row.label }}</td><td>{{ row.value }}</td></tr>
                </tbody>
              </table>
            </div>
            <details style="margin-top:10px">
              <summary style="cursor:pointer;font-size:0.82rem;color:var(--text-muted)">📋 原始数据（高级调试）</summary>
              <pre style="background:var(--bg-dark);padding:12px;border-radius:8px;font-size:0.85rem;overflow:auto;margin-top:6px">{{ JSON.stringify(analytics.imageResult.result, null, 2) }}</pre>
            </details>
          </div>
        </div>

        <!-- 任务列表 -->
        <div v-if="analytics.jobs.length > 0" class="card" style="margin-bottom:20px">
          <div class="card-header">📋 分析任务</div>
          <div class="file-list">
            <div v-for="j in analytics.jobs" :key="j.id" class="file-item" style="cursor:pointer" @click="viewJob(j.id)">
              <span>
                {{ kindLabel(j.kind) }}
                <span class="badge" :class="j.status === 'done' ? 'badge-success' : j.status === 'error' ? 'badge-danger' : 'badge-warning'" style="margin-left:8px">
                  {{ j.status }}
                </span>
                <span style="color:var(--text-muted);font-size:0.82rem;margin-left:8px">{{ j.id }}</span>
              </span>
            </div>
          </div>
        </div>


      </div>

      <!-- MONITOR TAB -->
      <div v-if="tab === 'monitor'">
        <div v-if="analytics.engineOk === false" class="card" style="margin-bottom:20px;border-left:4px solid var(--danger)">
          <div class="card-header">⚠️ 监控引擎未就绪</div>
          <p style="color:var(--text-muted);font-size:0.9rem">{{ analytics.engineErr }}</p>
        </div>

        <div class="card" style="margin-bottom:20px">
          <div class="card-header">📡 实时监控（摄像头 / RTSP / 视频流）</div>

          <!-- 视频源 -->
          <label style="display:flex;align-items:center;gap:8px;margin-bottom:14px;font-size:0.9rem;cursor:pointer">
            <input type="checkbox" v-model="monitor.camera" /> 📷 使用本机摄像头（浏览器推流）
          </label>

          <div v-if="!monitor.camera" style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
            <div>
              <label style="font-size:0.9rem;color:var(--text-muted)">视频源（0=摄像头 / rtsp:// / http://）</label>
              <input v-model="monitor.source" class="input" style="margin-top:6px" placeholder="例如：0 或 rtsp://admin:pwd@192.168.1.64/stream" />
            </div>
            <div>
              <label style="font-size:0.9rem;color:var(--text-muted)">或选择项目内视频（循环播放）</label>
              <select v-model="monitor.fileId" class="input" style="margin-top:6px">
                <option :value="null">不选，使用上面的视频源</option>
                <option v-for="f in videoFiles" :key="f.id" :value="f.id">{{ f.filename }}</option>
              </select>
            </div>
          </div>

          <!-- 类型 -->
          <div style="display:flex;gap:10px;margin-bottom:14px;flex-wrap:wrap">
            <button class="btn" :class="monitor.kind === 'traffic' ? 'btn-primary' : 'btn-outline'" @click="monitor.kind = 'traffic'">🚗 交通计数</button>
            <button class="btn" :class="monitor.kind === 'lanes' ? 'btn-primary' : 'btn-outline'" @click="monitor.kind = 'lanes'">🛣️ 车道计数</button>
            <button class="btn" :class="monitor.kind === 'parking' ? 'btn-primary' : 'btn-outline'" @click="monitor.kind = 'parking'">🅿️ 停车监控</button>
            <button class="btn" :class="monitor.kind === 'zone' ? 'btn-primary' : 'btn-outline'" @click="monitor.kind = 'zone'">🚧 安全区告警</button>
          </div>

          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;margin-bottom:14px">
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">imgsz</label>
              <select v-model="monitor.imgsz" class="input">
                <option :value="640">640</option>
                <option :value="960">960</option>
              </select>
            </div>
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">conf</label>
              <input v-model.number="monitor.conf" type="number" step="0.05" class="input" />
            </div>
            <div>
              <label style="font-size:0.85rem;color:var(--text-muted)">帧间隔（越大越快）</label>
              <input v-model.number="monitor.every" type="number" min="1" max="10" class="input" />
            </div>
          </div>

          <!-- 类型专属 -->
          <div v-if="monitor.kind === 'traffic'" style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">计数线（归一化坐标 0~1，JSON）</label>
            <textarea v-model="monitor.lines" rows="4" class="input" style="font-family:monospace;font-size:0.85rem"></textarea>
          </div>
          <div v-if="monitor.kind === 'lanes'" style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">车道区域（归一化坐标 0~1，JSON，可画多个）</label>
            <textarea v-model="monitor.laneZones" rows="4" class="input" style="font-family:monospace;font-size:0.85rem" placeholder='留空 = 尚未画车道'></textarea>
          </div>
          <div v-if="monitor.kind === 'parking'" style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">停车区域（可选，留空则统计整个画面）</label>
            <textarea v-model="monitor.areas" rows="4" class="input" style="font-family:monospace;font-size:0.85rem" placeholder='留空 = 统计整个画面的停车/移动'></textarea>
          </div>
          <div v-if="monitor.kind === 'zone'" style="margin-bottom:14px">
            <label style="font-size:0.85rem;color:var(--text-muted)">警戒区域（归一化坐标 0~1，JSON）</label>
            <textarea v-model="monitor.zones" rows="4" class="input" style="font-family:monospace;font-size:0.85rem"></textarea>
            <div style="margin-top:8px">
              <label style="font-size:0.85rem;color:var(--text-muted)">驻留告警阈值（秒）</label>
              <input v-model.number="monitor.dwellS" type="number" step="0.1" class="input" style="width:140px" />
            </div>
          </div>

          <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
            <button class="btn btn-primary" @click="startMonitor">▶ 开始监控</button>
            <button class="btn btn-outline" @click="openDraw('monitor')">🎨 绘制线/区域</button>
            <button v-if="monitor.sessions.length" class="btn btn-danger btn-sm" @click="stopAllSessions">⏹ 停止全部</button>
            <span v-if="monitor.msg" :class="`toast toast-${monitor.msgType}`" style="position:static">{{ monitor.msg }}</span>
          </div>
        </div>

        <!-- 实时画面网格（多会话并排） -->
        <div v-if="monitor.sessions.length" class="sessions-grid">
          <div v-for="sess in monitor.sessions" :key="sess.id" class="card session-card">
            <div class="card-header" style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
              <span>📺 {{ kindLabel(sess.kind) }} <span style="color:var(--text-muted);font-size:0.8rem">#{{ sess.id.slice(0, 6) }}</span></span>
              <span style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                <span v-if="sess.stopped" class="badge badge-warning">已停止</span>
                <span v-else-if="sess.stats" class="badge" :class="sess.stats.status === 'running' ? 'badge-success' : 'badge-warning'">{{ statusLabel(sess.stats.status) }}</span>
                <span v-if="!sess.stopped" class="badge" :class="sess.connected ? 'badge-success' : 'badge-warning'">{{ sess.connected ? '已连接' : '未连接' }}</span>
                <button v-if="!sess.stopped" class="btn btn-danger btn-sm" @click="stopSession(sess)">⏹ 停止</button>
                <button v-if="sess.frameUrl" class="btn btn-outline btn-sm" @click="zoomed = sess">🔍 放大</button>
                <button class="btn btn-outline btn-sm" @click="removeSession(sess)">✕</button>
              </span>
            </div>
            <div v-if="sess.frameUrl" style="position:relative;cursor:zoom-in" @click="zoomed = sess" title="点击放大查看">
              <img :src="sess.frameUrl" style="width:100%;max-height:300px;border-radius:8px;background:#000;display:block" />
              <div v-if="sess.stopped" style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,0.45);border-radius:8px;color:#fff;font-size:0.9rem">已停止 · 点击可放大查看</div>
            </div>
            <div v-else-if="sess.stats && sess.stats.status === 'error'" class="loading-center" style="padding:20px">
              <span style="color:var(--danger)">⚠️ 视频源打开失败：{{ sess.stats.error || '未知错误' }}</span>
            </div>
            <div v-else class="loading-center" style="padding:20px">
              <div class="spinner"></div>
              <span>{{ sess.connected ? '正在接收画面…' : '正在连接…' }}</span>
            </div>

            <div v-if="sess.stats && sess.stats.type === 'zone' && sess.stats.alerts > 0" style="margin-top:10px;background:rgba(239,68,68,0.15);border:1px solid var(--danger);border-radius:8px;padding:10px;font-size:0.85rem;color:var(--danger);line-height:1.6">
              🚨 已触发 {{ sess.stats.alerts }} 次驻留告警<span v-if="sess.stats.hot && sess.stats.hot.length"> · 告警区域：{{ sess.stats.hot.join('、') }}</span> · 当前区域内有 {{ sess.stats.in_zone_now }} 人
            </div>

            <div v-if="sess.stats" style="margin-top:12px">
              <div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:8px">
                <span class="badge badge-info">⚡ 处理 {{ sess.stats.fps || 0 }} 帧/秒</span>
                <span class="badge badge-info">🎞 已处理 {{ sess.stats.frames || 0 }} 帧</span>
                <span v-if="sess.stats.type === 'traffic'" class="badge badge-info">🚗 通行 {{ chartMetric(sess.stats) }}</span>
                <span v-if="sess.stats.type === 'lanes'" class="badge badge-info">🛣️ 车辆 {{ chartMetric(sess.stats) }}</span>
                <span v-if="sess.stats.type === 'parking'" class="badge badge-info">🅿️ 停车 {{ chartMetric(sess.stats) }}</span>
                <span v-if="sess.stats.type === 'zone'" class="badge" :class="sess.stats.alerts > 0 ? 'badge-danger' : 'badge-success'">⚠️ {{ sess.stats.alerts || 0 }} 告警</span>
              </div>
              <canvas :ref="el => setChartEl(sess, el)" width="320" height="100" style="width:100%;border-radius:8px;background:var(--bg);margin-bottom:8px"></canvas>
              <div v-if="sess.stats.events?.length" style="max-height:110px;overflow:auto;margin-bottom:8px">
                <div v-for="(ev, i) in sess.stats.events.slice().reverse()" :key="i" style="font-size:0.8rem;color:var(--warning);padding:2px 0">
                  ⚠ {{ eventText(ev, sess.stats.type) }}
                </div>
              </div>
              <details style="margin-top:8px">
                <summary style="cursor:pointer;font-size:0.82rem;color:var(--text-muted)">📋 原始数据（高级调试）</summary>
                <pre style="background:var(--bg-dark);padding:10px;border-radius:8px;font-size:0.78rem;overflow:auto;max-height:180px;margin-top:6px">{{ JSON.stringify(sess.stats, null, 2) }}</pre>
              </details>
            </div>
          </div>
        </div>
      </div>
    </main>

    <!-- 放大查看 Modal -->
    <div v-if="zoomed" class="draw-modal-backdrop" @click.self="zoomed = null">
      <div class="draw-modal" style="max-width:1100px">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
          <span style="font-size:1.1rem;font-weight:600">📺 {{ kindLabel(zoomed.kind) }} <span style="color:var(--text-muted);font-size:0.8rem">#{{ zoomed.id.slice(0, 6) }}</span></span>
          <button class="btn btn-outline btn-sm" @click="zoomed = null">✕ 关闭</button>
        </div>
        <img v-if="zoomed.frameUrl" :src="zoomed.frameUrl" style="width:100%;border-radius:8px;background:#000" />
        <div v-if="zoomed.stats" style="display:flex;gap:12px;flex-wrap:wrap;margin-top:12px">
          <span class="badge badge-info">⚡ 处理 {{ zoomed.stats.fps || 0 }} 帧/秒</span>
          <span class="badge badge-info">🎞 已处理 {{ zoomed.stats.frames || 0 }} 帧</span>
          <span v-if="zoomed.stats.type === 'zone'" class="badge" :class="zoomed.stats.alerts > 0 ? 'badge-danger' : 'badge-success'">⚠️ {{ zoomed.stats.alerts || 0 }} 告警</span>
          <span v-if="zoomed.stats.type === 'traffic'" class="badge badge-info">🚗 通行 {{ chartMetric(zoomed.stats) }}</span>
          <span v-if="zoomed.stats.type === 'lanes'" class="badge badge-info">🛣️ 车辆 {{ chartMetric(zoomed.stats) }}</span>
          <span v-if="zoomed.stats.type === 'parking'" class="badge badge-info">🅿️ 停车 {{ chartMetric(zoomed.stats) }}</span>
        </div>
        <div v-if="zoomed.stats && zoomed.stats.events?.length" style="margin-top:10px;max-height:200px;overflow:auto">
          <div v-for="(ev, i) in zoomed.stats.events.slice().reverse()" :key="i" style="font-size:0.82rem;color:var(--warning);padding:2px 0">
            ⚠ {{ eventText(ev, zoomed.stats.type) }}
          </div>
        </div>
      </div>
    </div>

    <!-- 绘制工具 Modal -->
    <div v-if="draw.open" class="draw-modal-backdrop" @click.self="draw.open = false">
      <div class="draw-modal">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
          <span style="font-size:1.15rem;font-weight:600">🎨 绘制{{ draw.mode === 'line' ? '计数线' : '区域' }}</span>
          <button class="btn btn-outline btn-sm" @click="draw.open = false">✕ 关闭</button>
        </div>
        <div style="display:flex;gap:10px;margin-bottom:12px;flex-wrap:wrap">
          <button class="btn btn-sm" :class="draw.mode === 'line' ? 'btn-primary' : 'btn-outline'" @click="draw.mode = 'line'; clearDraw()">📏 画线（交通计数）</button>
          <button class="btn btn-sm" :class="draw.mode === 'polygon' ? 'btn-primary' : 'btn-outline'" @click="draw.mode = 'polygon'; clearDraw()">🔲 画多边形（区域）</button>
          <button v-if="draw.kind === 'zone'" class="btn btn-sm" :class="draw.mode === 'ellipse' ? 'btn-primary' : 'btn-outline'" @click="draw.mode = 'ellipse'; clearDraw()">⭕ 画椭圆（区域）</button>
        </div>
        <div style="display:flex;gap:10px;align-items:center;margin-bottom:12px;flex-wrap:wrap">
          <label style="font-size:0.85rem;color:var(--text-muted);white-space:nowrap">名称</label>
          <input v-model="draw.shapeName" class="input" style="flex:1;min-width:200px" placeholder="给下一个图形命名，如：大门入口、警戒区（留空自动编号）" />
        </div>
        <canvas ref="drawCanvas" width="800" height="450" @click="onDrawClick" @mousedown="onDrawMouseDown" @mousemove="onDrawMouseMove" @mouseup="onDrawMouseUp" @mouseleave="onDrawMouseUp" style="width:100%;border-radius:8px;cursor:crosshair;background:#0f172a"></canvas>
        <div v-if="draw.err" style="font-size:0.85rem;color:var(--warning);margin-top:10px;line-height:1.5">⚠️ {{ draw.err }}</div>
        <div v-else-if="!draw.background" style="font-size:0.85rem;color:var(--text-muted);margin-top:10px">正在加载画面…</div>
        <div v-if="draw.lines.length || draw.polys.length || draw.ellipses.length" style="margin-top:12px">
          <div style="font-size:0.85rem;color:var(--text-muted);margin-bottom:6px">已绘制（可修改名称）</div>
          <div v-for="(l, i) in draw.lines" :key="'l'+i" style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
            <span style="font-size:0.82rem;color:var(--text-muted);white-space:nowrap">线{{ i+1 }}</span>
            <input v-model="l.name" class="input" style="flex:1" />
            <button class="btn btn-outline btn-sm" @click="draw.lines.splice(i,1); renderDraw()">✕</button>
          </div>
          <div v-for="(p, i) in draw.polys" :key="'p'+i" style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
            <span style="font-size:0.82rem;color:var(--text-muted);white-space:nowrap">区域{{ i+1 }}</span>
            <input v-model="p.name" class="input" style="flex:1" />
            <button class="btn btn-outline btn-sm" @click="draw.polys.splice(i,1); renderDraw()">✕</button>
          </div>
          <div v-for="(e, i) in draw.ellipses" :key="'e'+i" style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
            <span style="font-size:0.82rem;color:var(--text-muted);white-space:nowrap">椭圆{{ i+1 }}</span>
            <input v-model="e.name" class="input" style="flex:1" />
            <button class="btn btn-outline btn-sm" @click="draw.ellipses.splice(i,1); renderDraw()">✕</button>
          </div>
        </div>
        <p style="font-size:0.82rem;color:var(--text-muted);margin-top:8px">
          {{ draw.mode === 'line' ? '点击两次画一条计数线，可画多条；画在车流上。' : draw.mode === 'ellipse' ? '按住拖拽画一个椭圆（可拉大拉小），松开完成；可画多个。' : '依次点击顶点，点「闭合多边形」完成一个区域；可画多个区域。' }}
        </p>
        <div style="display:flex;gap:10px;margin-top:12px;flex-wrap:wrap">
          <button v-if="draw.mode === 'polygon'" class="btn btn-outline btn-sm" @click="closePolygon">🔒 闭合多边形</button>
          <button class="btn btn-outline btn-sm" @click="clearDraw">🧹 清除</button>
          <button class="btn btn-primary" @click="applyDraw">✅ 应用坐标</button>
        </div>
      </div>
    </div>

    <!-- 确认对话框 -->
    <div v-if="confirmDialog.open" class="draw-modal-backdrop" @click.self="confirmDialog.open = false">
      <div class="draw-modal" style="max-width:420px">
        <div style="font-size:1.15rem;font-weight:600;margin-bottom:10px">{{ confirmDialog.title }}</div>
        <p style="color:var(--text-muted);line-height:1.6;margin-bottom:20px">{{ confirmDialog.message }}</p>
        <div style="display:flex;gap:12px;justify-content:flex-end">
          <button class="btn btn-outline" @click="confirmDialog.open = false">取消</button>
          <button class="btn btn-danger" @click="confirmOk">确定</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed, reactive, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import api, { analyticsApi, monitorApi, indexApi } from '../api'
import ResultCard from '../components/ResultCard.vue'
import AgentAssistant from '../components/AgentAssistant.vue'
import { authUrl, getThumbUrl, formatSize, formatTime, classLabel, kindLabel, statusLabel, directionLabel, eventText } from '../utils'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const projectId = computed(() => route.params.id)
const project = ref(null)
const tab = ref('upload')
const jobTimer = ref(null)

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
const uploadProgress = ref(0)
const uploadMsg = ref('')
const uploadMsgType = ref('success')

// Files
const files = ref([])
// 文件列表分页
const filePage = ref(1)
const filePageSize = ref(20)
const totalFilePages = computed(() => Math.max(1, Math.ceil(files.value.length / filePageSize.value)))
const pagedFiles = computed(() => {
  const start = (filePage.value - 1) * filePageSize.value
  return files.value.slice(start, start + filePageSize.value)
})

// Index
const indexing = ref(false)
const indexMsg = ref('')
const indexMsgType = ref('success')
const indexJob = ref(null)
const indexTimer = ref(null)
const indexPercent = computed(() => {
  if (!indexJob.value || !indexJob.value.total) return 0
  return Math.round((indexJob.value.processed / indexJob.value.total) * 100)
})

// Search
const searchText = ref('')
const searchUnderstand = ref(false)
const searchTopK = ref(10)
const searching = ref(false)
const searchDone = ref(false)
const searchResults = ref([])
const refFile = ref(null)
const refPreviewUrl = ref('')
const searchHistory = ref([])
const searchMsg = ref('')
const searchMsgType = ref('success')
const searchAbort = ref(null)

// 全局提示与确认框
const pageMsg = ref('')
const pageMsgType = ref('success')
const confirmDialog = reactive({
  open: false,
  title: '',
  message: '',
  onOk: null,
})

// --- Analytics ---
const analytics = reactive({
  engineOk: null,          // null=未知 true=就绪 false=未就绪
  engineErr: '',
  videoFileId: null,
  kind: 'traffic',
  imgsz: 640,
  conf: 0.3,
  maxSeconds: null,
  every: 1,
  align: false,
  dwellS: 0.5,
  trafficLines: '[]',
  parkingAreas: '[]',
  zoneZones: '[]',
  laneZones: '[]',
  submitting: false,
  msg: '',
  msgType: 'success',
  jobs: [],
  currentJob: null,
  // 单图分析
  imageFileId: null,
  imageKind: 'count',
  imageImgsz: 960,
  imageConf: 0.3,
  imageTiles: '',
  imageAreas: '[]',
  imageZones: '[]',
  imageSubmitting: false,
  imageMsg: '',
  imageMsgType: 'success',
  imageResult: null,
})

// --- Monitor ---
const drawCanvas = ref(null)
const zoomed = ref(null)
const monitor = reactive({
  camera: false,
  source: '',
  fileId: null,
  kind: 'traffic',
  imgsz: 640,
  conf: 0.3,
  every: 1,
  dwellS: 0.5,
  lines: '[]',
  areas: '[]',
  zones: '[]',
  laneZones: '[]',
  msg: '',
  msgType: 'success',
  sessions: [],
})

// 绘制工具状态（图像坐标，应用时转为归一化 0~1）
const draw = reactive({
  open: false,
  mode: 'line',
  target: 'monitor',       // monitor | analyticsVideo | analyticsImage
  kind: 'traffic',         // traffic | parking | zone
  shapeName: '',
  imgUrl: '',
  err: '',
  imgW: 0,
  imgH: 0,
  background: null,
  offX: 0,
  offY: 0,
  scale: 1,
  pts: [],
  poly: [],
  dragging: false,
  lines: [],
  polys: [],
  ellipses: [],
  pendingLines: [],
  pendingPolys: [],
  pendingEllipses: [],
})

const videoFiles = computed(() => files.value.filter(f => f.file_type === 'video' && !f.missing))
const imageFiles = computed(() => files.value.filter(f => f.file_type === 'image' && !f.missing))
const eventKeys = computed(() => {
  const evs = analytics.currentJob?.result?.data?.events || []
  if (evs.length === 0) return []
  return Object.keys(evs[0])
})

// 单图分析结果 -> 表格行
const imageResultRows = computed(() => {
  const res = analytics.imageResult?.result
  if (!res) return []
  const rows = []
  if (analytics.imageKind === 'count') {
    for (const [area, classes] of Object.entries(res.counts || {})) {
      const detail = Object.entries(classes || {}).map(([c, n]) => `${c}×${n}`).join('、')
      rows.push({ label: area, value: detail || '0' })
    }
    if (res.outside) rows.push({ label: '区域外', value: res.outside })
    if (res.total_objects != null) rows.push({ label: '总目标数', value: res.total_objects })
  } else if (analytics.imageKind === 'parking') {
    for (const [area, n] of Object.entries(res.counts || {})) rows.push({ label: area, value: n })
    if (res.total_vehicles != null) rows.push({ label: '总车辆', value: res.total_vehicles })
  } else {
    for (const [zone, n] of Object.entries(res.inside || {})) rows.push({ label: zone, value: n })
    if (res.people != null) rows.push({ label: '总人数', value: res.people })
  }
  return rows
})

// 视频分析 summary -> 表格行（traffic 用 summary，parking 从 timeline 提取）
const jobSummaryRows = computed(() => {
  const d = analytics.currentJob?.result?.data
  if (!d) return []
  const kind = analytics.currentJob?.kind
  const rows = []
  if (kind === 'traffic') {
    const s = d.summary || {}
    for (const [line, info] of Object.entries(s)) {
      const bc = Object.entries(info.by_class || {}).map(([c, io]) => `${classLabel(c)}(进${io[0]}/出${io[1]})`).join('、')
      rows.push({ label: line, value: `进 ${info.in} · 出 ${info.out}${bc ? ' · ' + bc : ''}` })
    }
  } else if (kind === 'parking') {
    const tl = d.timeline || []
    if (tl.length) {
      const last = tl[tl.length - 1]
      const counts = last[1] || {}
      const moving = last[2] || 0
      for (const [k, v] of Object.entries(counts)) {
        rows.push({ label: k, value: v == null ? '视野外' : `${v} 辆` })
      }
      rows.push({ label: '移动车辆', value: `${moving} 辆` })
    }
  } else if (kind === 'lanes') {
    const s = d.summary || {}
    for (const [zone, info] of Object.entries(s)) {
      rows.push({ label: zone, value: `峰值 ${info.peak} 辆 · 平均 ${info.avg} 辆` })
    }
  }
  return rows
})

// 一句话结果总结（给普通用户看的顶部结论）
const jobHeadline = computed(() => {
  const d = analytics.currentJob?.result?.data
  if (!d) return ''
  const kind = analytics.currentJob?.kind
  if (kind === 'traffic') {
    const s = d.summary || {}
    let totalIn = 0, totalOut = 0
    for (const info of Object.values(s)) {
      totalIn += info.in || 0
      totalOut += info.out || 0
    }
    return `📊 共统计 ${totalIn + totalOut} 次通行：进入 ${totalIn} 次，离开 ${totalOut} 次`
  }
  if (kind === 'parking') {
    const tl = d.timeline || []
    if (!tl.length) return ''
    const last = tl[tl.length - 1]
    const counts = last[1] || {}
    const moving = last[2] || 0
    const parked = Object.values(counts).filter(v => v != null).reduce((a, b) => a + b, 0)
    return `🅿️ 当前停车 ${parked} 辆，移动 ${moving} 辆`
  }
  if (kind === 'zone') {
    const st = d.stats || {}
    return `🚨 共触发 ${st.alerts || 0} 次驻留告警，区域内最多同时 ${st.max_in_zone || 0} 人`
  }
  if (kind === 'lanes') {
    const s = d.summary || {}
    const peak = Object.values(s).reduce((a, b) => a + (b.peak || 0), 0)
    return `🛣️ 各车道峰值合计 ${peak} 辆（详情见下方摘要表）`
  }
  return ''
})

// 视频分析 stats -> 表格行
const jobStatsRows = computed(() => {
  const s = analytics.currentJob?.result?.data?.stats
  if (!s) return []
  const rows = []
  if (s.alerts != null) rows.push({ label: '告警次数', value: s.alerts })
  if (s.max_in_zone != null) rows.push({ label: '区域内最多人数', value: s.max_in_zone })
  return rows
})

// 分析进度百分比
const jobPercent = computed(() => {
  const p = analytics.currentJob?.progress
  if (!p || !p.total) return 0
  return Math.round((p.processed / p.total) * 100)
})

// 视频分析事件表（中文化）
const jobEventHeaders = computed(() => {
  const kind = analytics.currentJob?.kind
  if (kind === 'traffic') return ['时间(秒)', '计数线', '类别', '方向']
  if (kind === 'zone') return ['时间(秒)', '区域', '事件']
  return ['时间(秒)', '事件']
})
const jobEventRows = computed(() => {
  const kind = analytics.currentJob?.kind
  const evs = analytics.currentJob?.result?.data?.events || []
  if (kind === 'traffic') {
    return evs.map(e => [e.time_s, e.line, classLabel(e.class), directionLabel(e.direction)])
  }
  if (kind === 'zone') {
    return evs.map(e => [e.time_s, e.zone, e.event === 'ALERT' ? '驻留告警' : `离开（驻留${String(e.event).replace('left after ', '')}）`])
  }
  return evs.map(e => [e.time_s ?? '', e.event ?? ''])
})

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
    filePage.value = 1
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
  uploadProgress.value = 0
  uploadMsg.value = ''
  try {
    const form = new FormData()
    for (const f of selectedFiles.value) form.append('files', f)
    const res = await api.post(`/projects/${projectId.value}/files/upload`, form, {
      onUploadProgress: (e) => {
        if (e.total) uploadProgress.value = Math.round((e.loaded / e.total) * 100)
      }
    })
    uploadMsg.value = `成功上传 ${res.data.count} 个文件`
    uploadMsgType.value = 'success'
    selectedFiles.value = []
    uploadProgress.value = 0
    await refreshStatus()
    await loadFiles()
  } catch (e) {
    uploadMsg.value = e.response?.data?.detail || '上传失败'
    uploadMsgType.value = 'error'
  } finally {
    uploading.value = false
    uploadProgress.value = 0
  }
}

// --- Index ---
async function runIndex() {
  indexing.value = true
  indexMsg.value = ''
  let started = false
  try {
    const res = await indexApi.run(projectId.value)
    if (res.data.job_id) {
      started = true
      pollIndexJob(res.data.job_id)
    } else {
      indexMsg.value = res.data.message || '没有待索引的文件'
      indexMsgType.value = 'success'
      await refreshStatus()
      await loadFiles()
    }
  } catch (e) {
    indexMsg.value = e.response?.data?.detail || '索引失败'
    indexMsgType.value = 'error'
  } finally {
    if (!started) indexing.value = false
  }
}

function pollIndexJob(jobId) {
  clearInterval(indexTimer.value)
  indexTimer.value = setInterval(async () => {
    try {
      const res = await indexApi.job(projectId.value, jobId)
      indexJob.value = res.data
      if (res.data.status === 'done' || res.data.status === 'error') {
        clearInterval(indexTimer.value)
        indexTimer.value = null
        indexMsg.value = res.data.status === 'done' ? res.data.message : ('索引失败：' + (res.data.error || ''))
        indexMsgType.value = res.data.status === 'done' ? 'success' : 'error'
        indexing.value = false
        await refreshStatus()
        await loadFiles()
      }
    } catch (e) {
      clearInterval(indexTimer.value)
      indexTimer.value = null
      indexing.value = false
      indexMsg.value = '获取索引状态失败：' + (e.response?.data?.detail || e.message)
      indexMsgType.value = 'error'
    }
  }, 1500)
}

async function clearIndex() {
  askConfirm('清空索引', '确定清空所有索引数据？该操作会把所有文件标记为未索引。', async () => {
    try {
      await indexApi.clear(projectId.value)
      indexJob.value = null
      indexMsg.value = '索引已清空'
      indexMsgType.value = 'success'
      await refreshStatus()
      await loadFiles()
    } catch (e) {
      indexMsg.value = '清空失败：' + (e.response?.data?.detail || e.message)
      indexMsgType.value = 'error'
    }
  })
}

// --- Search ---
async function doSearch() {
  if (!searchText.value.trim()) return
  searchAbort.value = new AbortController()
  searching.value = true
  searchDone.value = false
  searchResults.value = []
  searchMsg.value = ''
  try {
    const form = new FormData()
    form.append('text', searchText.value)
    form.append('top_k', searchTopK.value)
    form.append('understand', searchUnderstand.value)
    const res = await api.post(`/projects/${projectId.value}/search/text`, form, { signal: searchAbort.value.signal })
    searchResults.value = res.data.results || []
    searchDone.value = true
    await loadSearchHistory()
  } catch (e) {
    if (isCancel(e)) {
      searchMsg.value = '已停止搜索'
      searchMsgType.value = 'success'
    } else {
      searchMsg.value = '搜索失败：' + (e.response?.data?.detail || e.message)
      searchMsgType.value = 'error'
    }
  } finally {
    searching.value = false
    searchAbort.value = null
  }
}

function handleRefSelect(e) {
  if (e.target.files.length > 0) {
    refFile.value = e.target.files[0]
    if (refPreviewUrl.value) URL.revokeObjectURL(refPreviewUrl.value)
    refPreviewUrl.value = URL.createObjectURL(refFile.value)
  }
  e.target.value = ''
}

async function doRefSearch() {
  if (!refFile.value) return
  searchAbort.value = new AbortController()
  searching.value = true
  searchDone.value = false
  searchResults.value = []
  searchMsg.value = ''
  try {
    const form = new FormData()
    form.append('file', refFile.value)
    form.append('top_k', searchTopK.value)
    const res = await api.post(`/projects/${projectId.value}/search/reference`, form, { signal: searchAbort.value.signal })
    searchResults.value = res.data.results || []
    searchDone.value = true
    await loadSearchHistory()
  } catch (e) {
    if (isCancel(e)) {
      searchMsg.value = '已停止搜索'
      searchMsgType.value = 'success'
    } else {
      searchMsg.value = '搜索失败：' + (e.response?.data?.detail || e.message)
      searchMsgType.value = 'error'
    }
  } finally {
    searching.value = false
    searchAbort.value = null
  }
}

function isCancel(e) {
  return !!e && (e.code === 'ERR_CANCELED' || e.name === 'CanceledError' || e.__CANCEL__ === true)
}

function stopSearch() {
  if (searchAbort.value) searchAbort.value.abort()
}

async function loadSearchHistory() {
  try {
    const res = await api.get(`/projects/${projectId.value}/search/history`)
    searchHistory.value = res.data || []
  } catch (e) { /* 忽略 */ }
}

function useHistory(h) {
  if (h.query_type === 'reference') return
  searchText.value = h.query_text
  searchTopK.value = h.top_k
  doSearch()
}

// --- Delete ---
async function deleteFile(fileId) {
  askConfirm('删除文件', '确定删除该文件？其磁盘文件也会被移除。', async () => {
    try {
      await api.delete(`/projects/${projectId.value}/files/${fileId}`)
      await loadFiles()
      await refreshStatus()
    } catch (e) {
      indexMsg.value = '删除失败：' + (e.response?.data?.detail || e.message)
      indexMsgType.value = 'error'
    }
  })
}

async function deleteProject() {
  askConfirm('删除项目', `确定删除项目"${project.value.name}"？此操作不可恢复，将同时删除文件、索引与分析产物。`, async () => {
    try {
      await api.delete(`/projects/${projectId.value}`)
      router.push('/')
    } catch (e) {
      pageMsg.value = '删除失败：' + (e.response?.data?.detail || e.message)
      pageMsgType.value = 'error'
    }
  })
}

// --- 确认框 ---
function askConfirm(title, message, onOk) {
  confirmDialog.title = title
  confirmDialog.message = message
  confirmDialog.onOk = onOk
  confirmDialog.open = true
}

function confirmOk() {
  const fn = confirmDialog.onOk
  confirmDialog.open = false
  confirmDialog.onOk = null
  if (typeof fn === 'function') fn()
}

function doLogout() {
  auth.logout()
  router.push('/login')
}

// --- Analytics ---
async function checkEngine() {
  try {
    await analyticsApi.listModels(projectId.value)
    analytics.engineOk = true
    analytics.engineErr = ''
  } catch (e) {
    analytics.engineOk = false
    analytics.engineErr = e.response?.data?.detail || '分析引擎不可用'
  }
}

async function loadJobs() {
  try {
    const res = await analyticsApi.jobs(projectId.value)
    analytics.jobs = res.data.jobs || []
  } catch (e) { /* 忽略 */ }
}


function parseJson(text, label) {
  try {
    return JSON.parse(text)
  } catch (e) {
    throw new Error(`${label} JSON 解析失败：${e.message}`)
  }
}

async function startAnalysis() {
  if (!analytics.videoFileId) {
    analytics.msg = '请选择视频'
    analytics.msgType = 'error'
    return
  }
  if (analytics.kind === 'traffic' && !parseJson(analytics.trafficLines, '计数线').length) {
    analytics.msg = '请先点击「绘制线/区域」画一条计数线'
    analytics.msgType = 'error'
    return
  }
  if (analytics.kind === 'zone' && !parseJson(analytics.zoneZones, '警戒区域').length) {
    analytics.msg = '请先点击「绘制线/区域」画警戒区域'
    analytics.msgType = 'error'
    return
  }
  if (analytics.kind === 'lanes' && !parseJson(analytics.laneZones, '车道区域').length) {
    analytics.msg = '车道计数需要先画车道：点「🎨 绘制线/区域」→ 用「画多边形」圈出每个车道 → 点「闭合多边形」→ 「✅ 应用坐标」'
    analytics.msgType = 'error'
    return
  }
  analytics.submitting = true
  analytics.msg = ''
  analytics.currentJob = null
  try {
    const base = {
      file_id: analytics.videoFileId,
      imgsz: analytics.imgsz,
      conf: analytics.conf,
      every: analytics.every,
    }
    if (analytics.maxSeconds) base.max_seconds = analytics.maxSeconds

    let res
    if (analytics.kind === 'traffic') {
      res = await analyticsApi.traffic(projectId.value, {
        ...base,
        lines: parseJson(analytics.trafficLines, '计数线'),
        align: analytics.align,
      })
    } else if (analytics.kind === 'parking') {
      res = await analyticsApi.parking(projectId.value, {
        ...base,
        areas: parseJson(analytics.parkingAreas, '停车区域'),
      })
    } else if (analytics.kind === 'lanes') {
      res = await analyticsApi.lanes(projectId.value, {
        ...base,
        zones: parseJson(analytics.laneZones, '车道区域'),
      })
    } else {
      const payload = { ...base, dwell_s: analytics.dwellS }
      const zones = parseJson(analytics.zoneZones, '警戒区域')
      payload.zones = zones || []
      res = await analyticsApi.zones(projectId.value, payload)
    }

    analytics.msg = '已提交，正在分析…'
    analytics.msgType = 'success'
    await loadJobs()
    await pollJob(res.data.job_id)
  } catch (e) {
    analytics.msg = e.response?.data?.detail || e.message || '提交失败'
    analytics.msgType = 'error'
  } finally {
    analytics.submitting = false
  }
}

function viewJob(jobId) {
  pollJob(jobId)
}

async function pollJob(jobId) {
  clearInterval(jobTimer.value)
  jobTimer.value = setInterval(async () => {
    try {
      const res = await analyticsApi.job(projectId.value, jobId)
      analytics.currentJob = res.data
      if (['done', 'error', 'cancelled'].includes(res.data.status)) {
        clearInterval(jobTimer.value)
        jobTimer.value = null
        if (res.data.status === 'done') { analytics.msg = '分析完成'; analytics.msgType = 'success' }
        else if (res.data.status === 'cancelled') { analytics.msg = '分析已停止'; analytics.msgType = 'error' }
        else { analytics.msg = '分析失败'; analytics.msgType = 'error' }
        await loadJobs()
      }
    } catch (e) {
      clearInterval(jobTimer.value)
      jobTimer.value = null
      analytics.msg = '获取任务状态失败：' + (e.response?.data?.detail || e.message)
      analytics.msgType = 'error'
    }
  }, 1500)
}

async function cancelAnalysis() {
  const jobId = analytics.currentJob?.id
  if (!jobId) return
  try {
    await analyticsApi.cancel(projectId.value, jobId)
    analytics.msg = '正在停止分析…'
    analytics.msgType = 'success'
  } catch (e) {
    analytics.msg = '停止失败：' + (e.response?.data?.detail || e.message)
    analytics.msgType = 'error'
  }
}

async function runImageAnalysis() {
  if (!analytics.imageFileId) {
    analytics.imageMsg = '请选择图片'
    analytics.imageMsgType = 'error'
    return
  }
  if (analytics.imageKind !== 'zone' && !parseJson(analytics.imageAreas, '分区').length) {
    analytics.imageMsg = '请先点击「绘制区域」画分区'
    analytics.imageMsgType = 'error'
    return
  }
  if (analytics.imageKind === 'zone' && !parseJson(analytics.imageZones, '警戒区').length) {
    analytics.imageMsg = '请先点击「绘制区域」画警戒区'
    analytics.imageMsgType = 'error'
    return
  }
  analytics.imageSubmitting = true
  analytics.imageMsg = ''
  analytics.imageResult = null
  try {
    const base = { file_id: analytics.imageFileId, imgsz: analytics.imageImgsz, conf: analytics.imageConf }
    if (analytics.imageTiles.trim()) base.tiles = analytics.imageTiles.trim()

    let res
    if (analytics.imageKind === 'count') {
      res = await analyticsApi.imageCount(projectId.value, {
        ...base,
        areas: parseJson(analytics.imageAreas, '分区'),
      })
    } else if (analytics.imageKind === 'parking') {
      res = await analyticsApi.imageParking(projectId.value, {
        ...base,
        areas: parseJson(analytics.imageAreas, '分区'),
      })
    } else {
      res = await analyticsApi.imageZones(projectId.value, {
        ...base,
        zones: parseJson(analytics.imageZones, '警戒区'),
      })
    }
    analytics.imageResult = res.data
    analytics.imageMsg = '分析完成'
    analytics.imageMsgType = 'success'
  } catch (e) {
    analytics.imageMsg = e.response?.data?.detail || e.message || '分析失败'
    analytics.imageMsgType = 'error'
  } finally {
    analytics.imageSubmitting = false
  }
}

// --- Monitor ---
function wsUrl(sessionId) {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  let host = location.hostname
  // Vite 仅监听 IPv4 的 127.0.0.1，若浏览器把 localhost 解析成 ::1 会导致 WS 连不上，统一改用 127.0.0.1
  if (host === 'localhost' || host === '::1' || host === '[::1]') host = '127.0.0.1'
  const port = location.port || (location.protocol === 'https:' ? '443' : '80')
  return `${proto}://${host}:${port}/api/projects/${projectId.value}/monitor/${sessionId}/ws`
}

function chartMetric(stats) {
  if (!stats) return 0
  if (stats.type === 'traffic') return Object.values(stats.totals || {}).reduce((a, b) => a + b, 0)
  if (stats.type === 'parking') return stats.parked || 0
  if (stats.type === 'zone') return stats.in_zone_now || 0
  if (stats.type === 'lanes') return stats.total || 0
  return 0
}

function setChartEl(sess, el) {
  if (el) sess.chartEl = el
}

function drawChart(sess) {
  const c = sess.chartEl
  if (!c || sess.history.length < 2) return
  const ctx = c.getContext('2d')
  const w = c.width, h = c.height
  ctx.clearRect(0, 0, w, h)
  ctx.fillStyle = '#0f172a'
  ctx.fillRect(0, 0, w, h)
  const vals = sess.history.map(x => x.v)
  const max = Math.max(1, ...vals)
  const min = Math.min(0, ...vals)
  const range = max - min || 1
  ctx.strokeStyle = '#818cf8'
  ctx.lineWidth = 2
  ctx.beginPath()
  sess.history.forEach((p, i) => {
    const x = (i / (sess.history.length - 1)) * (w - 20) + 10
    const y = h - 10 - ((p.v - min) / range) * (h - 30)
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)
  })
  ctx.stroke()
  ctx.fillStyle = '#94a3b8'
  ctx.font = '11px sans-serif'
  ctx.fillText(`max ${max}  ·  当前 ${vals[vals.length - 1]}`, 10, 14)
}

function onWsMessage(sess, event) {
  if (typeof event.data === 'string') {
    try {
      const stats = JSON.parse(event.data)
      sess.stats = stats
      sess.history.push({ t: Date.now(), v: chartMetric(stats) })
      if (sess.history.length > 240) sess.history.shift()
      drawChart(sess)
    } catch (e) { /* 忽略非 JSON */ }
  } else if (event.data instanceof Blob) {
    const url = URL.createObjectURL(event.data)
    if (sess.frameUrl) URL.revokeObjectURL(sess.frameUrl)
    sess.frameUrl = url
  } else if (event.data instanceof ArrayBuffer) {
    const blob = new Blob([event.data], { type: 'image/jpeg' })
    const url = URL.createObjectURL(blob)
    if (sess.frameUrl) URL.revokeObjectURL(sess.frameUrl)
    sess.frameUrl = url
  }
}

function openWs(sess) {
  const ws = new WebSocket(wsUrl(sess.id))
  ws.binaryType = 'blob'
  ws.onopen = () => { sess.connected = true }
  ws.onmessage = (e) => onWsMessage(sess, e)
  ws.onclose = () => { sess.running = false; sess.connected = false }
  ws.onerror = () => { sess.connected = false }
  sess.ws = ws
}

async function startCamera(sess) {
  const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 1280, height: 720 } })
  sess.localStream = stream
  sess.localVideo = document.createElement('video')
  sess.localVideo.srcObject = stream
  sess.localVideo.muted = true
  await sess.localVideo.play()
  sess.canvasEl = document.createElement('canvas')
  sess.canvasEl.width = sess.localVideo.videoWidth || 1280
  sess.canvasEl.height = sess.localVideo.videoHeight || 720
  sess.cameraTimer = setInterval(() => sendCameraFrame(sess), 150)
}

function sendCameraFrame(sess) {
  const v = sess.localVideo
  const c = sess.canvasEl
  if (!v || !c || v.readyState < 2) return
  const ctx = c.getContext('2d')
  ctx.drawImage(v, 0, 0, c.width, c.height)
  c.toBlob(blob => {
    if (blob && sess.ws && sess.ws.readyState === WebSocket.OPEN) {
      sess.ws.send(blob)
    }
  }, 'image/jpeg', 0.7)
}

async function startMonitor() {
  if (monitor.camera) {
    if (!navigator.mediaDevices?.getUserMedia) {
      monitor.msg = '浏览器不支持摄像头（需 HTTPS 或 localhost）'
      monitor.msgType = 'error'
      return
    }
  } else {
    const hasSource = monitor.source.trim() !== ''
    const hasFile = monitor.fileId !== null && monitor.fileId !== undefined
    if (!hasSource && !hasFile) {
      monitor.msg = '请填写视频源或选择项目内视频'
      monitor.msgType = 'error'
      return
    }
  }

  if (monitor.kind === 'traffic' && !parseJson(monitor.lines, '计数线').length) {
    monitor.msg = '请先点击「绘制线/区域」画一条计数线'
    monitor.msgType = 'error'
    return
  }
  if (monitor.kind === 'zone' && !parseJson(monitor.zones, '警戒区域').length) {
    monitor.msg = '请先点击「绘制线/区域」画警戒区域'
    monitor.msgType = 'error'
    return
  }
  if (monitor.kind === 'lanes' && !parseJson(monitor.laneZones, '车道区域').length) {
    monitor.msg = '车道计数需要先画车道：点「🎨 绘制线/区域」→ 用「画多边形」圈出每个车道 → 「闭合多边形」→ 「✅ 应用坐标」'
    monitor.msgType = 'error'
    return
  }

  monitor.msg = ''
  try {
    const payload = { kind: monitor.kind, imgsz: monitor.imgsz, conf: monitor.conf, every: monitor.every, camera: monitor.camera }
    if (!monitor.camera) {
      if (monitor.fileId !== null && monitor.fileId !== undefined) payload.file_id = monitor.fileId
      else payload.source = monitor.source.trim()
    }

    if (monitor.kind === 'traffic') {
      payload.lines = parseJson(monitor.lines, '计数线')
    } else if (monitor.kind === 'parking') {
      payload.areas = parseJson(monitor.areas, '停车区域')
    } else if (monitor.kind === 'lanes') {
      payload.zones = parseJson(monitor.laneZones, '车道区域')
    } else {
      payload.zones = parseJson(monitor.zones, '警戒区域')
      payload.dwell_s = monitor.dwellS
    }

    const res = await monitorApi.start(projectId.value, payload)
    const sess = reactive({
      id: res.data.session_id,
      kind: monitor.kind,
      running: true,
      connected: false,
      stopped: false,
      frameUrl: '',
      stats: null,
      history: [],
      ws: null,
      cameraTimer: null,
      localStream: null,
      localVideo: null,
      canvasEl: null,
      chartEl: null,
    })
    if (monitor.camera) {
      try {
        await startCamera(sess)
      } catch (e) {
        monitor.msg = '无法打开摄像头：' + (e.message || e)
        monitor.msgType = 'error'
        await monitorApi.stop(projectId.value, sess.id).catch(() => {})
        return
      }
    }
    monitor.sessions.push(sess)
    openWs(sess)
    monitor.msg = `已启动监控 #${sess.id.slice(0, 6)}`
    monitor.msgType = 'success'
  } catch (e) {
    monitor.msg = e.response?.data?.detail || e.message || '启动失败'
    monitor.msgType = 'error'
  }
}

async function stopSession(sess) {
  clearInterval(sess.cameraTimer)
  if (sess.localStream) { sess.localStream.getTracks().forEach(t => t.stop()) }
  if (sess.ws) { try { sess.ws.close() } catch (e) { /* 忽略 */ } }
  if (sess.id && !sess.stopped) { try { await monitorApi.stop(projectId.value, sess.id) } catch (e) { /* 忽略 */ } }
  sess.running = false
  sess.connected = false
  sess.stopped = true
}

function removeSession(sess) {
  clearInterval(sess.cameraTimer)
  if (sess.localStream) { sess.localStream.getTracks().forEach(t => t.stop()) }
  if (sess.ws) { try { sess.ws.close() } catch (e) { /* 忽略 */ } }
  if (sess.id) { monitorApi.stop(projectId.value, sess.id).catch(() => {}) }
  if (zoomed.value === sess) zoomed.value = null
  const i = monitor.sessions.indexOf(sess)
  if (i >= 0) monitor.sessions.splice(i, 1)
}

async function stopAllSessions() {
  for (const s of [...monitor.sessions]) await stopSession(s)
  monitor.msg = '已停止全部监控'
  monitor.msgType = 'success'
}

// --- 绘制工具 ---
function openDraw(target = 'monitor') {
  draw.target = target
  if (target === 'monitor') draw.kind = monitor.kind
  else if (target === 'analyticsVideo') draw.kind = analytics.kind
  else draw.kind = (analytics.imageKind === 'zone') ? 'zone' : 'parking'

  draw.mode = draw.kind === 'traffic' ? 'line' : 'polygon'
  draw.shapeName = ''
  draw.lines = []; draw.polys = []; draw.ellipses = []; draw.pts = []; draw.poly = []
  draw.background = null
  draw.err = ''
  draw.imgW = 0; draw.imgH = 0
  draw.open = true

  // 回显当前配置中已存在的图形（归一化坐标，待画面加载后转为图像坐标）
  draw.pendingLines = []
  draw.pendingPolys = []
  draw.pendingEllipses = []
  const parseArr = (s) => { try { return JSON.parse(s || '[]') || [] } catch (e) { return [] } }
  if (draw.kind === 'traffic') {
    draw.pendingLines = parseArr(draw.target === 'monitor' ? monitor.lines : analytics.trafficLines)
  } else {
    let srcJson = ''
    if (draw.target === 'monitor') {
      srcJson = draw.kind === 'parking' ? monitor.areas
        : draw.kind === 'lanes' ? monitor.laneZones
        : monitor.zones
    }
    else if (draw.target === 'analyticsVideo') {
      srcJson = draw.kind === 'parking' ? analytics.parkingAreas
        : draw.kind === 'lanes' ? analytics.laneZones
        : analytics.zoneZones
    }
    else srcJson = draw.kind === 'zone' ? analytics.imageZones : analytics.imageAreas
    const arr = parseArr(srcJson)
    draw.pendingPolys = arr.filter(z => z.pts)
    draw.pendingEllipses = arr.filter(z => z.a && z.b)
  }

  let src = ''
  if (target === 'monitor') {
    const running = monitor.sessions.find(s => s.frameUrl)
    if (running) {
      src = running.frameUrl
    } else {
      // 未启动监控时，若已选择项目内视频作为监控源，则直接在其画面上绘制
      const f = videoFiles.value.find(x => x.id === monitor.fileId)
      if (f) src = f.url
    }
    if (!src) draw.err = '请先在下方选择「项目内视频」作为监控源，或启动监控后再绘制'
  } else if (target === 'analyticsVideo') {
    const f = videoFiles.value.find(x => x.id === analytics.videoFileId)
    if (f) src = f.url
    else draw.err = '请先在上方「选择视频」中选定一个视频，再绘制区域'
  } else {
    const f = imageFiles.value.find(x => x.id === analytics.imageFileId)
    if (f) src = f.url
    else draw.err = '请先在上方「选择图片」中选定一张图片，再绘制区域'
  }
  draw.imgUrl = src
  if (src) loadDrawImage(src)
  else nextTick(() => renderDraw())
}

function loadDrawImage(src) {
  // 先用去除查询参数的原始路径判断类型（authUrl 会追加 ?token= 导致后缀匹配失效）
  const isVideo = /\.(mp4|avi|mov|mkv)$/i.test((src || '').split('?')[0])
  src = authUrl(src)
  if (isVideo) {
    const v = document.createElement('video')
    v.muted = true
    v.preload = 'auto'
    v.playsInline = true
    let hasFrame = false
    const grabFrame = () => {
      try {
        if (!v.videoWidth || !v.videoHeight) return
        const c = document.createElement('canvas')
        c.width = v.videoWidth
        c.height = v.videoHeight
        const ctx = c.getContext('2d')
        ctx.drawImage(v, 0, 0)
        const img = new Image()
        img.onload = () => { hasFrame = true; setDrawImage(img) }
        img.src = c.toDataURL('image/jpeg', 0.8)
      } catch (e) {
        draw.err = '无法从视频截取画面（可能是浏览器安全限制）'
      }
    }
    v.onloadeddata = () => {
      grabFrame()  // 首帧兜底，保证有画面可画
      try {
        const dur = Number.isFinite(v.duration) && v.duration > 0 ? v.duration : 2
        v.currentTime = Math.min(1.0, dur / 2)  // 尽量跳到中间帧，更有代表性
      } catch (e) { /* 忽略 */ }
    }
    v.onseeked = grabFrame
    v.onerror = () => { draw.err = '视频加载失败，请确认文件存在且为有效视频' }
    // 兜底：2 秒后仍未取到画面则再取一次当前帧
    setTimeout(() => { if (!hasFrame) grabFrame() }, 2000)
    v.src = src
    v.load()
  } else {
    const img = new Image()
    img.onload = () => setDrawImage(img)
    img.onerror = () => { draw.err = '图片加载失败' }
    img.src = src
  }
}

function setDrawImage(img) {
  draw.imgW = img.naturalWidth || img.width
  draw.imgH = img.naturalHeight || img.height
  draw.background = img
  // 回填已有图形（归一化 -> 图像坐标）
  if (draw.pendingLines && draw.pendingLines.length) {
    draw.lines = draw.pendingLines.map(l => ({
      name: l.name || 'Line',
      a: [l.a[0] * draw.imgW, l.a[1] * draw.imgH],
      b: [l.b[0] * draw.imgW, l.b[1] * draw.imgH],
      labels: l.labels || ['towards', 'away']
    }))
  }
  if (draw.pendingPolys && draw.pendingPolys.length) {
    draw.polys = draw.pendingPolys.map(p => ({
      name: p.name || 'Zone',
      pts: (p.pts || []).map(pt => [pt[0] * draw.imgW, pt[1] * draw.imgH])
    }))
  }
  if (draw.pendingEllipses && draw.pendingEllipses.length) {
    draw.ellipses = draw.pendingEllipses.map(e => ({
      name: e.name || '椭圆',
      a: [e.a[0] * draw.imgW, e.a[1] * draw.imgH],
      b: [e.b[0] * draw.imgW, e.b[1] * draw.imgH],
    }))
  }
  nextTick(() => renderDraw())
}

function renderDraw() {
  const c = drawCanvas.value
  if (!c) return
  const ctx = c.getContext('2d')
  ctx.clearRect(0, 0, c.width, c.height)
  ctx.fillStyle = '#0f172a'
  ctx.fillRect(0, 0, c.width, c.height)
  if (draw.background && draw.imgW > 0) {
    const s = Math.min(c.width / draw.imgW, c.height / draw.imgH)
    draw.scale = s
    draw.offX = (c.width - draw.imgW * s) / 2
    draw.offY = (c.height - draw.imgH * s) / 2
    ctx.drawImage(draw.background, draw.offX, draw.offY, draw.imgW * s, draw.imgH * s)
  }
  const toC = p => [draw.offX + p[0] * draw.scale, draw.offY + p[1] * draw.scale]

  draw.lines.forEach(l => {
    const [x1, y1] = toC(l.a); const [x2, y2] = toC(l.b)
    ctx.strokeStyle = '#22c55e'; ctx.lineWidth = 3
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke()
    ctx.fillStyle = '#22c55e'; ctx.font = '12px sans-serif'; ctx.fillText(l.name, x1 + 4, y1 - 4)
  })
  draw.polys.forEach(p => {
    ctx.strokeStyle = '#ef4444'; ctx.fillStyle = 'rgba(239,68,68,0.2)'; ctx.lineWidth = 2
    ctx.beginPath()
    p.pts.forEach((pt, i) => { const [x, y] = toC(pt); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y) })
    ctx.closePath(); ctx.fill(); ctx.stroke()
    const [x, y] = toC(p.pts[0]); ctx.fillStyle = '#ef4444'; ctx.fillText(p.name, x + 4, y - 4)
  })
  draw.ellipses.forEach(el => {
    const [x1, y1] = toC(el.a); const [x2, y2] = toC(el.b)
    const cx = (x1 + x2) / 2, cy = (y1 + y2) / 2
    const rx = Math.abs(x2 - x1) / 2, ry = Math.abs(y2 - y1) / 2
    ctx.strokeStyle = '#ef4444'; ctx.fillStyle = 'rgba(239,68,68,0.2)'; ctx.lineWidth = 2
    ctx.beginPath(); ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
    ctx.fillStyle = '#ef4444'; ctx.fillText(el.name, x1 + 4, y1 - 4)
  })
  if (draw.poly.length) {
    ctx.strokeStyle = '#f59e0b'; ctx.lineWidth = 2
    ctx.beginPath()
    draw.poly.forEach((pt, i) => { const [x, y] = toC(pt); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y) })
    if (draw.poly.length > 1) ctx.stroke()
    draw.poly.forEach(pt => { const [x, y] = toC(pt); ctx.fillStyle = '#f59e0b'; ctx.beginPath(); ctx.arc(x, y, 4, 0, Math.PI * 2); ctx.fill() })
  }
  if (draw.pts.length) {
    draw.pts.forEach(pt => { const [x, y] = toC(pt); ctx.fillStyle = '#f59e0b'; ctx.beginPath(); ctx.arc(x, y, 4, 0, Math.PI * 2); ctx.fill() })
    if (draw.pts.length === 2) {
      const [x1, y1] = toC(draw.pts[0]); const [x2, y2] = toC(draw.pts[1])
      if (draw.mode === 'ellipse') {
        ctx.strokeStyle = '#f59e0b'; ctx.lineWidth = 1
        ctx.strokeRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1))
        ctx.beginPath(); ctx.ellipse((x1 + x2) / 2, (y1 + y2) / 2, Math.abs(x2 - x1) / 2, Math.abs(y2 - y1) / 2, 0, 0, Math.PI * 2); ctx.stroke()
      } else {
        ctx.strokeStyle = '#f59e0b'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke()
      }
    }
  }
}

function getCanvasPoint(e) {
  const c = drawCanvas.value
  if (!c) return null
  const rect = c.getBoundingClientRect()
  const x = (e.clientX - rect.left) / rect.width * c.width
  const y = (e.clientY - rect.top) / rect.height * c.height
  return [(x - draw.offX) / (draw.scale || 1), (y - draw.offY) / (draw.scale || 1)]
}

function onDrawClick(e) {
  if (draw.mode === 'ellipse') return  // 椭圆用拖拽，不走点击
  const c = drawCanvas.value
  if (!c || !draw.background) return
  const p = getCanvasPoint(e)
  if (!p) return
  const [ix, iy] = p
  if (draw.mode === 'line') {
    draw.pts.push([ix, iy])
    if (draw.pts.length === 2) {
      const name = draw.shapeName.trim() || `线 ${draw.lines.length + 1}`
      draw.lines.push({ name, a: draw.pts[0], b: draw.pts[1] })
      draw.pts = []
      draw.shapeName = ''
    }
  } else {
    draw.poly.push([ix, iy])
  }
  renderDraw()
}

function onDrawMouseDown(e) {
  if (draw.mode !== 'ellipse' || !draw.background) return
  const p = getCanvasPoint(e)
  if (!p) return
  draw.dragging = true
  draw.pts = [p, p]
  renderDraw()
}

function onDrawMouseMove(e) {
  if (draw.mode !== 'ellipse' || !draw.dragging) return
  const p = getCanvasPoint(e)
  if (!p) return
  draw.pts[1] = p
  renderDraw()
}

function onDrawMouseUp(e) {
  if (draw.mode !== 'ellipse' || !draw.dragging) return
  draw.dragging = false
  const p = getCanvasPoint(e)
  if (p) draw.pts[1] = p
  if (draw.pts.length === 2 && draw.pts[0] && draw.pts[1]) {
    const dx = Math.abs(draw.pts[0][0] - draw.pts[1][0])
    const dy = Math.abs(draw.pts[0][1] - draw.pts[1][1])
    if (dx < 3 && dy < 3) {
      draw.pts = []
      renderDraw()
      return
    }
    const name = draw.shapeName.trim() || `椭圆 ${draw.ellipses.length + 1}`
    draw.ellipses.push({ name, a: draw.pts[0], b: draw.pts[1] })
    draw.pts = []
    draw.shapeName = ''
    renderDraw()
  }
}

function closePolygon() {
  if (draw.poly.length >= 3) {
    const name = draw.shapeName.trim() || `区域 ${draw.polys.length + 1}`
    draw.polys.push({ name, pts: [...draw.poly] })
    draw.poly = []
    draw.shapeName = ''
    renderDraw()
  }
}

function clearDraw() {
  draw.lines = []; draw.polys = []; draw.ellipses = []; draw.pts = []; draw.poly = []
  renderDraw()
}

function applyDraw() {
  if (!draw.imgW || !draw.imgH) {
    draw.err = '尚未加载到画面，无法应用坐标，请确认已选择视频/图片'
    return
  }
  const norm = (p) => [+(p[0] / draw.imgW).toFixed(4), +(p[1] / draw.imgH).toFixed(4)]
  const n = draw.mode === 'line' ? draw.lines.length : (draw.polys.length + draw.ellipses.length)
  if (draw.mode === 'line') {
    const lines = draw.lines.map(l => ({ name: l.name, a: norm(l.a), b: norm(l.b), labels: ['towards', 'away'] }))
    if (!lines.length) { draw.err = '还没有画线，请先在画面上点两次画一条计数线'; return }
    if (draw.target === 'monitor') monitor.lines = JSON.stringify(lines, null, 2)
    else analytics.trafficLines = JSON.stringify(lines, null, 2)
  } else {
    const polys = draw.polys.map(p => ({ name: p.name, pts: p.pts.map(norm) }))
    const ellipses = draw.ellipses.map(e => ({ name: e.name, a: norm(e.a), b: norm(e.b) }))
    // 椭圆仅用于警戒区（zone）；停车/分区只用多边形
    const zones = draw.kind === 'zone' ? [...polys, ...ellipses] : polys
    if (!zones.length) {
      draw.err = draw.mode === 'ellipse'
        ? '还没有画椭圆，请先在画面上点两次（外接矩形对角）画一个椭圆'
        : '还没有画区域，请先依次点击顶点画一个多边形，再点「闭合多边形」'
      return
    }
    const json = JSON.stringify(zones, null, 2)
    if (draw.target === 'monitor') {
      if (draw.kind === 'parking') monitor.areas = json
      else if (draw.kind === 'lanes') monitor.laneZones = json
      else monitor.zones = json
    } else if (draw.target === 'analyticsVideo') {
      if (draw.kind === 'parking') analytics.parkingAreas = json
      else if (draw.kind === 'lanes') analytics.laneZones = json
      else analytics.zoneZones = json
    } else {
      if (draw.kind === 'zone') analytics.imageZones = json
      else analytics.imageAreas = json
    }
  }
  draw.open = false
  monitor.msg = `已应用 ${n} 个图形到配置`
  monitor.msgType = 'success'
}

onMounted(async () => {
  await loadProject()
  await refreshStatus()
  await loadFiles()
  await loadSearchHistory()
  await checkEngine()
  await loadJobs()
})

onUnmounted(() => {
  clearInterval(indexTimer.value)
  clearInterval(jobTimer.value)
  if (refPreviewUrl.value) URL.revokeObjectURL(refPreviewUrl.value)
  for (const s of monitor.sessions) {
    clearInterval(s.cameraTimer)
    if (s.localStream) { s.localStream.getTracks().forEach(t => t.stop()) }
    if (s.ws) { try { s.ws.close() } catch (e) { /* 忽略 */ } }
    if (s.id) { monitorApi.stop(projectId.value, s.id).catch(() => {}) }
  }
})
</script>
