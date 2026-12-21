<template>
  <div class="page">
    <h2 class="page-title">成本中心</h2>
    <div class="page-desc">每次模型调用均落账，支持按类别与按集统计、预算预警与硬阈值暂停</div>

    <div class="stat-grid" v-if="data">
      <StatCard label="总预算" :value="`¥${data.budget.project_budget}`" />
      <StatCard label="已消耗" :value="`¥${data.budget.spent.toFixed(2)}`" :color="data.budget.warning ? '#dc2626' : '#059669'" />
      <StatCard label="剩余" :value="`¥${data.budget.remaining.toFixed(2)}`" />
      <StatCard label="单集均值" :value="`¥${avgPerEpisode.toFixed(2)}`" :hint="`${episodeCount} 集`" />
    </div>

    <div class="two-col" v-if="data">
      <div class="panel">
        <div class="panel-head"><h3>按类别成本</h3></div>
        <div ref="chartEl" style="height: 280px" />
      </div>
      <div class="panel">
        <div class="panel-head"><h3>按集成本</h3></div>
        <div ref="chartEl2" style="height: 280px" />
      </div>
    </div>

    <div class="panel" v-if="data">
      <div class="panel-head">
        <h3>调用流水</h3>
        <div class="toolbar" style="margin: 0"><el-button size="small" @click="load">刷新</el-button></div>
      </div>
      <el-table :data="data.items" size="small" height="320">
        <el-table-column prop="created_at" label="时间" width="170">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column prop="episode_id" label="剧集" width="90" />
        <el-table-column prop="category" label="类别" width="90" />
        <el-table-column prop="amount" label="金额" width="100">
          <template #default="{ row }">¥{{ row.amount.toFixed(4) }}</template>
        </el-table-column>
        <el-table-column prop="note" label="说明" min-width="260" show-overflow-tooltip />
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import api from '../api'
import StatCard from '../components/StatCard.vue'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const data = ref(null)
const chartEl = ref(null)
const chartEl2 = ref(null)
let c1 = null
let c2 = null

const episodeCount = computed(() => Object.keys(data.value?.by_episode || {}).filter((k) => k !== 'project').length)
const avgPerEpisode = computed(() => {
  const by = data.value?.by_episode || {}
  const values = Object.entries(by).filter(([k]) => k !== 'project').map(([, v]) => v)
  return values.length ? values.reduce((a, b) => a + b, 0) / values.length : 0
})
const fmt = (v) => (v ? new Date(v).toLocaleString('zh-CN', { hour12: false }) : '')

function draw() {
  if (!data.value) return
  const cats = Object.entries(data.value.by_category || {})
  c1 = c1 || echarts.init(chartEl.value)
  c1.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 20, top: 20, bottom: 40 },
    xAxis: { type: 'category', data: cats.map((c) => c[0]) },
    yAxis: { type: 'value', name: '元' },
    series: [{ type: 'bar', data: cats.map((c) => c[1].toFixed(2)), itemStyle: { color: '#4f7cff', borderRadius: [6, 6, 0, 0] } }],
  })
  const eps = Object.entries(data.value.by_episode || {}).filter(([k]) => k !== 'project')
  c2 = c2 || echarts.init(chartEl2.value)
  c2.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 50, right: 20, top: 20, bottom: 40 },
    xAxis: { type: 'category', data: eps.map((e) => e[0]) },
    yAxis: { type: 'value', name: '元' },
    series: [{ type: 'line', smooth: true, areaStyle: { opacity: 0.15 }, data: eps.map((e) => e[1].toFixed(2)), itemStyle: { color: '#7c3aed' } }],
  })
}

async function load() {
  if (!store.currentId) return
  data.value = await api.costs(store.currentId)
  await nextTick()
  draw()
}
onMounted(load)
watch(() => store.currentId, load)
onUnmounted(() => {
  c1?.dispose()
  c2?.dispose()
})
</script>

<style scoped>
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; }
@media (max-width: 1100px) { .two-col { grid-template-columns: 1fr; } }
</style>
