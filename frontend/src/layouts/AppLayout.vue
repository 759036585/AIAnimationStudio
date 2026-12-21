<template>
  <el-container class="layout">
    <el-aside width="208px" class="aside">
      <div class="brand">
        <div class="logo">AI</div>
        <div>
          <div class="brand-name">漫剧生产系统</div>
          <div class="brand-sub">AI Animation Studio</div>
        </div>
      </div>
      <el-menu :default-active="$route.path" router class="menu">
        <el-menu-item v-for="item in menu" :key="item.path" :index="item.path">
          <el-icon><component :is="item.meta.icon" /></el-icon>
          <span>{{ item.meta.title }}</span>
        </el-menu-item>
      </el-menu>
      <div class="provider-box">
        <div class="muted">模型通道</div>
        <div v-if="store.providers" class="provider-list">
          <div v-for="(v, k) in store.providers.providers" :key="k" class="provider-item">
            <span>{{ k }}</span><el-tag size="small" :type="v.provider.startsWith('mock') ? 'info' : 'success'">{{ v.provider }}</el-tag>
          </div>
        </div>
        <div v-else class="muted">加载中…</div>
      </div>
    </el-aside>

    <el-container>
      <el-header class="header">
        <div class="header-left">
          <el-select
            v-model="projectId"
            placeholder="选择项目"
            size="default"
            style="width: 260px"
            @change="onProjectChange"
          >
            <el-option v-for="p in store.projects" :key="p.id" :label="p.name" :value="p.id">
              <span>{{ p.name }}</span>
              <span class="muted" style="float: right">{{ p.status }}</span>
            </el-option>
          </el-select>
          <el-tag v-if="store.current" :type="statusType(store.current.status)" effect="light">
            {{ store.current.status }}
          </el-tag>
          <span v-if="store.current" class="muted">阶段：{{ store.current.current_stage }}</span>
        </div>
        <div class="header-right">
          <el-button @click="$router.push('/projects')">
            <el-icon><Plus /></el-icon>新建项目
          </el-button>
        </div>
      </el-header>
      <el-main class="main">
        <router-view v-if="hasProject || $route.path === '/projects' || $route.path === '/agents'" />
        <div v-else class="empty-tip">
          <el-empty description="还没有项目，先去创建一个漫剧项目吧">
            <el-button type="primary" @click="$router.push('/projects')">去创建</el-button>
          </el-empty>
        </div>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const route = useRoute()
const router = useRouter()
const projectId = ref(store.currentId)
watch(() => store.currentId, (v) => { projectId.value = v })

const menu = computed(() =>
  router.getRoutes().filter((r) => r.meta?.title && !r.meta.hidden && r.path !== '/episodes/:id')
)
const hasProject = computed(() => !!store.currentId)

function statusType(s) {
  return { RUNNING: 'success', PAUSED: 'warning', DRAFT: 'info', COMPLETED: 'success' }[s] || 'info'
}

function onProjectChange(id) {
  store.select(id)
  if (route.name === 'episode') router.push('/')
}

onMounted(async () => {
  await store.loadProjects()
  await store.loadProviders()
  if (store.currentId) await store.refreshOverview().catch(() => {})
  store.startPolling(5000)
})
onUnmounted(() => store.stopPolling())
</script>

<style scoped>
.layout { height: 100vh; }
.aside {
  background: #0f172a; color: #cbd5e1; display: flex; flex-direction: column;
  border-right: 1px solid #1e293b;
}
.brand { display: flex; gap: 10px; align-items: center; padding: 18px 16px; }
.logo {
  width: 38px; height: 38px; border-radius: 10px; display: grid; place-items: center;
  background: linear-gradient(135deg, var(--brand), var(--brand-2)); color: #fff; font-weight: 700;
}
.brand-name { font-size: 14px; color: #f8fafc; font-weight: 600; }
.brand-sub { font-size: 11px; color: #64748b; }
.menu { border-right: none; background: transparent; flex: 1; overflow-y: auto; }
.menu :deep(.el-menu-item) { color: #cbd5e1; height: 44px; }
.menu :deep(.el-menu-item:hover) { background: #1e293b; color: #fff; }
.menu :deep(.el-menu-item.is-active) { background: #1d4ed8; color: #fff; }
.provider-box { padding: 12px 16px; border-top: 1px solid #1e293b; }
.provider-list { display: grid; gap: 4px; margin-top: 6px; }
.provider-item { display: flex; justify-content: space-between; align-items: center; font-size: 11px; }
.header {
  background: #fff; border-bottom: 1px solid var(--border);
  display: flex; align-items: center; justify-content: space-between; height: 58px;
}
.header-left { display: flex; gap: 12px; align-items: center; }
.main { background: var(--bg); padding: 0; height: calc(100vh - 58px); overflow-y: auto; }
</style>
