<template>
  <div class="page">
    <h2 class="page-title">工作台</h2>
    <div class="page-desc">项目总览、生产进度与异常监控（每 5 秒自动刷新）</div>

    <template v-if="ov">
      <div class="stat-grid">
        <StatCard label="剧集进度" :value="`${doneCount}/${ov.episodes_total}`" hint="已完成 / 总集数" color="#2563eb" />
        <StatCard label="镜头进度" :value="`${ov.shots_approved}/${ov.shots_total}`" hint="已通过审核 / 已生成" color="#7c3aed" />
        <StatCard label="预算消耗" :value="`¥${ov.budget.spent.toFixed(2)}`" :hint="`总额 ¥${ov.budget.project_budget}`" color="#059669" />
        <StatCard label="运行中任务" :value="runningTasks" hint="PENDING + RUNNING" color="#d97706" />
      </div>

      <template v-for="risk in ov.risks" :key="risk.message">
        <el-alert
          :title="risk.message"
          :type="risk.level === 'critical' ? 'error' : 'warning'"
          show-icon
          :closable="false"
          style="margin-top: 14px"
        />
      </template>

      <div class="panel" style="margin-top: 16px">
        <div class="panel-head">
          <h3>剧集生产进度</h3>
          <div class="toolbar" style="margin: 0">
            <el-input-number v-model="batchRange[0]" :min="1" size="small" style="width: 90px" />
            <span class="muted">至</span>
            <el-input-number v-model="batchRange[1]" :min="1" size="small" style="width: 90px" />
            <el-button size="small" type="primary" @click="startBatch">批量生产</el-button>
            <el-button size="small" @click="togglePause">{{ ov.status === 'PAUSED' ? '恢复' : '暂停' }}项目</el-button>
          </div>
        </div>
        <el-table :data="ov.episodes" size="small" height="320" @row-click="openEpisode">
          <el-table-column prop="id" label="集号" width="90" />
          <el-table-column prop="title" label="标题" min-width="180" show-overflow-tooltip />
          <el-table-column label="状态" width="110">
            <template #default="{ row }"><StatusTag :status="row.status" /></template>
          </el-table-column>
          <el-table-column label="进度" min-width="160">
            <template #default="{ row }">
              <el-progress :percentage="Math.round(row.progress * 100)" :stroke-width="8" />
            </template>
          </el-table-column>
          <el-table-column label="操作" width="110" align="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click.stop="runEp(row)">生产</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div class="two-col">
        <div class="panel">
          <div class="panel-head"><h3>最近任务</h3><el-button link @click="$router.push('/agents')">全部任务</el-button></div>
          <el-table :data="ov.recent_tasks" size="small" height="260">
            <el-table-column prop="task_type" label="任务" min-width="150" show-overflow-tooltip />
            <el-table-column prop="agent_role" label="岗位" width="130" show-overflow-tooltip />
            <el-table-column label="状态" width="100">
              <template #default="{ row }"><StatusTag :status="row.status" /></template>
            </el-table-column>
            <el-table-column prop="cost" label="花费" width="80">
              <template #default="{ row }">¥{{ row.cost.toFixed(3) }}</template>
            </el-table-column>
          </el-table>
        </div>
        <div class="panel">
          <div class="panel-head"><h3>异常告警</h3></div>
          <el-empty v-if="!ov.recent_errors.length" description="暂无异常" :image-size="60" />
          <el-timeline v-else>
            <el-timeline-item
              v-for="e in ov.recent_errors"
              :key="e.id"
              :type="e.level === 'error' ? 'danger' : 'warning'"
              :timestamp="fmt(e.created_at)"
            >
              <div class="mono">{{ e.scope }}</div>
              <div>{{ e.message }}</div>
            </el-timeline-item>
          </el-timeline>
        </div>
      </div>
    </template>
    <el-empty v-else description="请先选择或创建项目" />
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import StatCard from '../components/StatCard.vue'
import StatusTag from '../components/StatusTag.vue'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const router = useRouter()
const ov = computed(() => store.overview)
const batchRange = ref([1, 5])

const doneCount = computed(() => ov.value?.episodes_by_status?.COMPLETED || 0)
const runningTasks = computed(() => {
  const t = ov.value?.tasks_by_status || {}
  return (t.PENDING || 0) + (t.RUNNING || 0)
})

function fmt(v) {
  return v ? new Date(v).toLocaleString('zh-CN', { hour12: false }) : ''
}
function openEpisode(row) {
  router.push(`/episodes/${row.id}`)
}
async function runEp(row) {
  await api.runEpisode(row.id, row.status === 'COMPLETED')
  ElMessage.success(`已投递 ${row.id}`)
  store.refreshOverview()
}
async function startBatch() {
  await api.batch(store.currentId, batchRange.value[0], batchRange.value[1])
  ElMessage.success(`已投递第 ${batchRange.value[0]}-${batchRange.value[1]} 集`)
}
async function togglePause() {
  if (ov.value.status === 'PAUSED') await api.resume(store.currentId)
  else await api.pause(store.currentId)
  store.refreshOverview()
}
</script>

<style scoped>
.two-col { display: grid; gap: 16px; grid-template-columns: 1.4fr 1fr; margin-top: 16px; }
@media (max-width: 1100px) { .two-col { grid-template-columns: 1fr; } }
</style>
