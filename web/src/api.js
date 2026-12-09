import axios from 'axios'

// 开发环境走 vite 代理，生产环境由 Nginx 反向代理到后端
const http = axios.create({ baseURL: '/api', timeout: 60000 })

function unwrap(promise) {
  return promise.then((resp) => resp.data.data)
}

export const listDocuments = () => unwrap(http.get('/documents'))

export const uploadDocument = (file) => {
  const form = new FormData()
  form.append('file', file)
  return unwrap(http.post('/documents', form))
}

export const startParse = (id) => unwrap(http.post(`/documents/${id}/parse`))

export const startExtract = (id) => unwrap(http.post(`/documents/${id}/extract`))

export const listEvents = (id) => unwrap(http.get(`/documents/${id}/events`))

// 删除文档：连带其事件、上传文件与解析产物，不可恢复
export const deleteDocument = (id) => unwrap(http.delete(`/documents/${id}`))

export const getTimeline = (params) => unwrap(http.get('/timeline', { params }))

// 报告是文件下载，交给浏览器处理 Content-Disposition
export const reportUrl = (params) => {
  const query = new URLSearchParams(params || {}).toString()
  return `/api/timeline/report${query ? `?${query}` : ''}`
}

// F3/F4：提交查询、查看任务列表与命中事件
export const createQuery = (query, documentIds) =>
  unwrap(http.post('/queries', {
    query,
    document_ids: documentIds && documentIds.length ? documentIds : null,
  }))

export const listTasks = () => unwrap(http.get('/tasks'))

export const getTask = (id) => unwrap(http.get(`/tasks/${id}`))

// F5：时间线摘要
export const createSummary = (documentIds) =>
  unwrap(http.post('/summaries', {
    document_ids: documentIds && documentIds.length ? documentIds : null,
  }))

export const summaryMdUrl = (id) => `/api/summaries/${id}/md`

// F6：分析报告（生成 / 打开 / 保存 / 下载）
export const createReport = (params) => unwrap(http.post('/reports', params))

export const listReports = () => unwrap(http.get('/reports'))

export const getReport = (id) => unwrap(http.get(`/reports/${id}`))

export const updateReport = (id, payload) => unwrap(http.put(`/reports/${id}`, payload))

export const reportMdUrl = (id) => `/api/reports/${id}/md`
