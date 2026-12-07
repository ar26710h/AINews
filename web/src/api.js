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
