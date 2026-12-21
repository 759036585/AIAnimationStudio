import { defineStore } from 'pinia'
import api from '../api'

export const useProjectStore = defineStore('project', {
  state: () => ({
    projects: [],
    currentId: localStorage.getItem('studio.currentProject') || '',
    overview: null,
    providers: null,
    loading: false,
    timer: null,
  }),
  getters: {
    current(state) {
      return state.projects.find((p) => p.id === state.currentId) || null
    },
  },
  actions: {
    async loadProjects() {
      this.projects = await api.listProjects()
      if (!this.currentId && this.projects.length) this.select(this.projects[0].id)
      return this.projects
    },
    select(id) {
      this.currentId = id
      localStorage.setItem('studio.currentProject', id)
      this.refreshOverview()
    },
    async refreshOverview() {
      if (!this.currentId) {
        this.overview = null
        return null
      }
      this.overview = await api.overview(this.currentId)
      return this.overview
    },
    async loadProviders() {
      this.providers = await api.providers()
    },
    startPolling(intervalMs = 4000) {
      this.stopPolling()
      this.timer = setInterval(() => {
        this.refreshOverview().catch(() => {})
      }, intervalMs)
    },
    stopPolling() {
      if (this.timer) clearInterval(this.timer)
      this.timer = null
    },
  },
})
