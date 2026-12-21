import axios from 'axios'

const http = axios.create({ baseURL: '/api', timeout: 60000 })

http.interceptors.response.use(
  (r) => r.data,
  (err) => {
    const msg = err?.response?.data?.detail || err.message || '请求失败'
    return Promise.reject(new Error(typeof msg === 'string' ? msg : JSON.stringify(msg)))
  }
)

export const api = {
  // system
  health: () => http.get('/system/health'),
  providers: () => http.get('/system/providers'),
  agents: () => http.get('/system/agents'),
  // projects
  listProjects: () => http.get('/projects'),
  createProject: (body) => http.post('/projects', body),
  getProject: (id) => http.get(`/projects/${id}`),
  updateProject: (id, body) => http.patch(`/projects/${id}`, body),
  overview: (id) => http.get(`/projects/${id}/overview`),
  bootstrap: (id) => http.post(`/projects/${id}/bootstrap`),
  pause: (id) => http.post(`/projects/${id}/pause`),
  resume: (id) => http.post(`/projects/${id}/resume`),
  batch: (id, start, end) => http.post(`/projects/${id}/batch`, { start, end }),
  episodes: (id) => http.get(`/projects/${id}/episodes`),
  characters: (id) => http.get(`/projects/${id}/characters`),
  scenes: (id) => http.get(`/projects/${id}/scenes`),
  tasks: (id, params = {}) => http.get(`/projects/${id}/tasks`, { params }),
  costs: (id) => http.get(`/projects/${id}/costs`),
  quality: (id, params = {}) => http.get(`/projects/${id}/quality`, { params }),
  events: (id) => http.get(`/projects/${id}/events`),
  // episodes
  episode: (id) => http.get(`/episodes/${id}`),
  episodeShots: (id) => http.get(`/episodes/${id}/shots`),
  runEpisode: (id, force = false) => http.post(`/episodes/${id}/run`, null, { params: { force } }),
  rerender: (id) => http.post(`/episodes/${id}/render`),
  rereview: (id) => http.post(`/episodes/${id}/review`),
  // shots
  regenerateShot: (id, body = {}) => http.post(`/shots/${id}/regenerate`, body),
  approveShot: (id) => http.post(`/shots/${id}/approve`),
  updateShot: (id, body) => http.patch(`/shots/${id}`, body),
  // tasks
  taskList: (params = {}) => http.get('/tasks', { params }),
  retryTask: (id) => http.post(`/tasks/${id}/retry`),
  cancelTask: (id) => http.post(`/tasks/${id}/cancel`),
  engineStatus: () => http.get('/tasks/engine/status'),
}

export default api
