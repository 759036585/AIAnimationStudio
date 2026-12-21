<template>
  <div class="page">
    <h2 class="page-title">质量审核</h2>
    <div class="page-desc">剧本 / 分镜 / 镜头 / 整集四级审核，问题可定位到具体镜头并触发返工</div>
    <div class="toolbar">
      <el-select v-model="epFilter" placeholder="全部剧集" clearable style="width: 200px" @change="load">
        <el-option v-for="e in episodes" :key="e.id" :label="e.id" :value="e.id" />
      </el-select>
      <el-radio-group v-model="statusFilter" size="small">
        <el-radio-button value="">全部</el-radio-button>
        <el-radio-button value="PASS">通过</el-radio-button>
        <el-radio-button value="REWORK">返工</el-radio-button>
        <el-radio-button value="FAIL">失败</el-radio-button>
      </el-radio-group>
      <div class="spacer" /><el-button size="small" @click="load">刷新</el-button>
    </div>

    <div class="panel">
      <el-table :data="filtered" size="small" height="calc(100vh - 250px)">
        <el-table-column prop="created_at" label="时间" width="160">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column prop="episode_id" label="剧集" width="90" />
        <el-table-column prop="target_type" label="对象" width="100" />
        <el-table-column prop="target_id" label="目标 ID" min-width="170" class-name="mono" />
        <el-table-column prop="score" label="评分" width="80">
          <template #default="{ row }">
            <span :style="{ color: row.score >= 90 ? '#059669' : row.score >= 75 ? '#d97706' : '#dc2626', fontWeight: 600 }">{{ row.score }}</span>
          </template>
        </el-table-column>
        <el-table-column label="结论" width="90">
          <template #default="{ row }"><StatusTag :status="row.status" /></template>
        </el-table-column>
        <el-table-column label="问题" min-width="320">
          <template #default="{ row }">
            <div v-if="!row.issues.length" class="muted">无问题</div>
            <div v-for="(i, idx) in row.issues.slice(0, 3)" :key="idx" class="issue">
              <el-tag size="small" :type="sevType(i.severity)">{{ i.severity }}</el-tag>
              <span v-if="i.shot_id" class="mono muted">{{ i.shot_id }}</span>
              <span>{{ i.description }}</span>
              <span v-if="i.suggested_fix" class="muted">→ {{ i.suggested_fix }}</span>
            </div>
            <div v-if="row.issues.length > 3" class="muted">… 共 {{ row.issues.length }} 项</div>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import api from '../api'
import StatusTag from '../components/StatusTag.vue'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const reports = ref([])
const episodes = ref([])
const epFilter = ref('')
const statusFilter = ref('')

const filtered = computed(() => reports.value.filter((r) => !statusFilter.value || r.status === statusFilter.value))
const fmt = (v) => (v ? new Date(v).toLocaleString('zh-CN', { hour12: false }) : '')
const sevType = (s) => ({ critical: 'danger', major: 'warning', minor: 'info' }[s] || 'info')

async function load() {
  if (!store.currentId) return
  const params = epFilter.value ? { episode_id: epFilter.value } : {}
  reports.value = await api.quality(store.currentId, params)
}
async function loadAll() {
  if (!store.currentId) return
  episodes.value = await api.episodes(store.currentId)
  await load()
}
onMounted(loadAll)
watch(() => store.currentId, loadAll)
</script>

<style scoped>
.issue { display: flex; gap: 6px; align-items: center; font-size: 12px; margin: 2px 0; flex-wrap: wrap; }
</style>
