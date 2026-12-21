<template>
  <div class="page">
    <h2 class="page-title">Agent 中心</h2>
    <div class="page-desc">岗位白名单、模型通道与任务运行日志（每个 Agent 输出均可追溯、重试）</div>

    <div class="stat-grid">
      <StatCard label="LLM" :value="pv?.providers?.llm?.provider || '-'" :hint="pv?.providers?.llm?.model" />
      <StatCard label="图像" :value="pv?.providers?.image?.provider || '-'" :hint="pv?.providers?.image?.model" />
      <StatCard label="视频" :value="pv?.providers?.video?.provider || '-'" :hint="pv?.providers?.video?.model" />
      <StatCard label="音频" :value="pv?.providers?.audio?.provider || '-'" :hint="pv?.providers?.audio?.model" />
    </div>

    <div class="panel" style="margin-top: 16px">
      <div class="panel-head">
        <h3>任务流</h3>
        <div class="toolbar" style="margin: 0">
          <el-select v-model="status" placeholder="全部状态" clearable size="small" style="width: 150px" @change="loadTasks">
            <el-option v-for="s in ['PENDING','RUNNING','COMPLETED','FAILED','MANUAL_REVIEW','CANCELLED']" :key="s" :label="s" :value="s" />
          </el-select>
          <el-button size="small" @click="loadTasks">刷新</el-button>
          <el-button size="small" :loading="live" @click="toggleLive">{{ live ? '停止刷新' : '自动刷新' }}</el-button>
        </div>
      </div>
      <el-table :data="tasks" size="small" height="360" @row-click="openTask">
        <el-table-column prop="task_type" label="任务类型" min-width="180" show-overflow-tooltip />
        <el-table-column prop="agent_role" label="岗位" width="150" />
        <el-table-column prop="episode_id" label="剧集" width="80" />
        <el-table-column label="状态" width="120"><template #default="{ row }"><StatusTag :status="row.status" /></template></el-table-column>
        <el-table-column label="次数" width="70"><template #default="{ row }">{{ row.attempt }}/{{ row.max_attempts }}</template></el-table-column>
        <el-table-column prop="cost" label="花费" width="80"><template #default="{ row }">¥{{ row.cost.toFixed(3) }}</template></el-table-column>
        <el-table-column prop="error" label="错误" min-width="200" show-overflow-tooltip />
        <el-table-column label="操作" width="110" align="right">
          <template #default="{ row }">
            <el-button link size="small" type="primary" @click.stop="retry(row)">重试</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="panel">
      <div class="panel-head"><h3>岗位白名单（{{ registry.length }}）</h3></div>
      <el-table :data="registry" size="small">
        <el-table-column prop="task_type" label="任务类型" width="230" class-name="mono" />
        <el-table-column prop="agent_role" label="岗位" width="190" />
        <el-table-column prop="agent_class" label="实现类" class-name="mono" />
      </el-table>
    </div>

    <el-drawer v-model="drawer" title="任务详情" size="520px">
      <template v-if="active">
        <div class="kv"><span>任务</span><span class="mono">{{ active.id }}</span></div>
        <div class="kv"><span>类型</span><span>{{ active.task_type }} · {{ active.agent_role }}</span></div>
        <div class="kv"><span>状态</span><StatusTag :status="active.status" /></div>
        <div class="kv"><span>幂等键</span><span class="mono small">{{ active.idempotency_key }}</span></div>
        <div class="kv"><span>错误</span><span>{{ active.error || '无' }}</span></div>
        <h4>日志</h4>
        <pre class="log">{{ (active.logs || []).join('\n') || '暂无日志' }}</pre>
        <h4>结果</h4>
        <pre class="log">{{ JSON.stringify(active.result, null, 2) }}</pre>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'
import StatCard from '../components/StatCard.vue'
import StatusTag from '../components/StatusTag.vue'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const pv = ref(null)
const registry = ref([])
const tasks = ref([])
const status = ref('')
const active = ref(null)
const drawer = ref(false)
const live = ref(false)
let timer = null

async function loadTasks() {
  if (!store.currentId) return
  tasks.value = await api.tasks(store.currentId, { limit: 120, ...(status.value ? { status: status.value } : {}) })
}
function openTask(row) {
  active.value = row
  drawer.value = true
}
async function retry(row) {
  try {
    await api.retryTask(row.id)
    ElMessage.success('已重新入队')
    loadTasks()
  } catch (e) {
    ElMessage.error(e.message)
  }
}
function toggleLive() {
  live.value = !live.value
  if (live.value) timer = setInterval(loadTasks, 3000)
  else clearInterval(timer)
}
onMounted(async () => {
  pv.value = await api.providers()
  registry.value = await api.agents()
  await loadTasks()
})
onUnmounted(() => timer && clearInterval(timer))
</script>

<style scoped>
.kv { display: flex; gap: 10px; font-size: 13px; margin: 6px 0; }
.kv span:first-child { width: 70px; color: var(--muted); flex: none; }
.small { font-size: 11px; word-break: break-all; }
.log { background: #0f172a; color: #cbd5e1; border-radius: 8px; padding: 10px; font-size: 11px; max-height: 260px; overflow: auto; }
</style>
