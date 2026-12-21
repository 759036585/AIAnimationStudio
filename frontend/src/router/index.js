import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  { path: '/', name: 'dashboard', component: () => import('../views/Dashboard.vue'), meta: { title: '工作台', icon: 'Odometer' } },
  { path: '/projects', name: 'projects', component: () => import('../views/Projects.vue'), meta: { title: '项目管理', icon: 'Folder' } },
  { path: '/episodes/:id', name: 'episode', component: () => import('../views/EpisodeDetail.vue'), meta: { title: '单集详情', hidden: true } },
  { path: '/scripts', name: 'scripts', component: () => import('../views/Scripts.vue'), meta: { title: '剧本管理', icon: 'Document' } },
  { path: '/characters', name: 'characters', component: () => import('../views/Characters.vue'), meta: { title: '人物资产', icon: 'User' } },
  { path: '/scenes', name: 'scenes', component: () => import('../views/Scenes.vue'), meta: { title: '场景资产', icon: 'PictureFilled' } },
  { path: '/storyboard', name: 'storyboard', component: () => import('../views/Storyboard.vue'), meta: { title: '分镜管理', icon: 'Film' } },
  { path: '/videos', name: 'videos', component: () => import('../views/VideoProduction.vue'), meta: { title: '视频生产', icon: 'VideoCamera' } },
  { path: '/audio', name: 'audio', component: () => import('../views/Audio.vue'), meta: { title: '音频管理', icon: 'Microphone' } },
  { path: '/editing', name: 'editing', component: () => import('../views/Editing.vue'), meta: { title: '剪辑中心', icon: 'Scissor' } },
  { path: '/quality', name: 'quality', component: () => import('../views/Quality.vue'), meta: { title: '质量审核', icon: 'CircleCheck' } },
  { path: '/agents', name: 'agents', component: () => import('../views/Agents.vue'), meta: { title: 'Agent 中心', icon: 'Cpu' } },
  { path: '/costs', name: 'costs', component: () => import('../views/Costs.vue'), meta: { title: '成本中心', icon: 'Money' } },
]

export default createRouter({ history: createWebHashHistory(), routes })
