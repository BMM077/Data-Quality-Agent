import axios from 'axios'

const api = axios.create({ baseURL: '/api', timeout: 120000 })

api.interceptors.response.use(r => r, e => {
  const msg = e.response?.data?.detail || e.message || 'Unknown error'
  return Promise.reject(new Error(msg))
})

export default api

export const rulesApi = {
  list: ()           => api.get('/rules/').then(r => r.data),
  create: (d)        => api.post('/rules/', d).then(r => r.data),
  update: (id, d)    => api.put(`/rules/${id}`, d).then(r => r.data),
  delete: (id)       => api.delete(`/rules/${id}`).then(r => r.data),
  toggle: (id)       => api.patch(`/rules/${id}/toggle`).then(r => r.data),
}

export const analyzeApi = {
  byPrompt:  (prompt, report_id) => api.post('/analyze/report-id', { prompt, report_id }).then(r => r.data),
  upload:    (file)              => { const fd = new FormData(); fd.append('file', file); return api.post('/analyze/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } }).then(r => r.data) },
  jobStatus: (id)                => api.get(`/analyze/jobs/${id}`).then(r => r.data),
  jobs:      ()                  => api.get('/analyze/jobs').then(r => r.data),
}
