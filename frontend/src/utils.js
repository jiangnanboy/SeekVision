// 觅影 — 前端纯工具函数（供多个组件复用）

export function authUrl(path) {
  // 给受保护的媒体 URL（/uploads、/analytics）附加 token 查询参数。
  // <img>/<video> 标签无法携带 Authorization 头，只能走 ?token=。
  if (!path) return ''
  if (/^(blob:|data:|https?:|wss?:)/i.test(path)) return path
  const token = localStorage.getItem('videorag_token')
  if (!token) return path
  const sep = path.includes('?') ? '&' : '?'
  return path + sep + 'token=' + encodeURIComponent(token)
}

export function getThumbUrl(path) {
  if (!path) return ''
  const parts = path.replace(/\\/g, '/').split('/')
  const idx = parts.indexOf('uploads')
  if (idx >= 0 && parts[idx + 1] && /^\d+$/.test(parts[idx + 1])) {
    return authUrl('/uploads/' + parts.slice(idx + 1).join('/'))
  }
  return ''
}

export function formatSize(bytes) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let i = 0
  let size = bytes
  while (size >= 1024 && i < units.length - 1) { size /= 1024; i++ }
  return size.toFixed(1) + ' ' + units[i]
}

export function formatTime(s) {
  if (!s) return ''
  return String(s).slice(0, 16).replace('T', ' ')
}

export const CLASS_CN = {
  person: '人员', car: '轿车', truck: '卡车', bus: '公交车',
  motorcycle: '摩托车', bicycle: '自行车'
}
export function classLabel(c) { return CLASS_CN[c] || c || '' }

export function kindLabel(kind) {
  return { traffic: '🚗 交通计数', lanes: '🛣️ 车道计数', parking: '🅿️ 停车监控', zone: '🚧 安全区告警' }[kind] || kind
}

export function statusLabel(s) {
  return { running: '运行中', ended: '已结束', error: '错误', stopped: '已停止', starting: '启动中' }[s] || s || ''
}

export function directionLabel(d) {
  return { in: '进入', out: '离开', towards: '正向', away: '反向' }[d] || d || ''
}

export function eventText(ev, type) {
  const t = ev.time_s != null ? ev.time_s + '秒' : ''
  if (type === 'zone') {
    const who = ev.track_id != null ? `人员#${ev.track_id}` : '人员'
    if (ev.event === 'ALERT') {
      const dwell = ev.dwell != null ? `，驻留 ${ev.dwell} 秒` : ''
      return `${t} ${who} 在「${ev.zone}」触发驻留告警${dwell}`
    }
    const dur = String(ev.event || '').replace('left after ', '')
    return `${t} ${who} 离开「${ev.zone}」（驻留 ${dur}）`
  }
  const who = ev.track_id != null ? ` #${ev.track_id}` : ''
  return `${t} ${classLabel(ev.class)}${who} ${directionLabel(ev.direction)}「${ev.line}」`
}
