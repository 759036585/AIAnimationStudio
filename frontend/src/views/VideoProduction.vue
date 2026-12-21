<template>
  <div class="page">
    <h2 class="page-title">视频生产</h2>
    <div class="page-desc">镜头级生成 / 审核 / 返工，失败只重跑问题镜头</div>
    <div class="toolbar">
      <el-select v-model="epId" placeholder="选择剧集" style="width: 260px" @change="load">
        <el-option v-for="e in episodes" :key="e.id" :label="`${e.id} · ${e.title}`" :value="e.id" />
      </el-select>
      <el-radio-group v-model="filter" size="small">
        <el-radio-button value="all">全部</el-radio-button>
        <el-radio-button value="APPROVED">已通过</el-radio-button>
        <el-radio-button value="REWORK">返工中</el-radio-button>
        <el-radio-button value="FAILED">失败</el-radio-button>
      </el-radio-group>
      <div class="spacer" />
      <el-button size="small" @click="load">刷新</el-button>
      <el-button size="small" type="primary" :disabled="!epId" @click="runAll">生产本集</el-button>
    </div>

    <el-empty v-if="!filtered.length" description="暂无镜头" />
    <div class="shot-grid">
      <div v-for="s in filtered" :key="s.id" class="shot-card">
        <div class="frame-wrap">
          <img v-if="s.video_uri" :src="s.video_uri" class="media-frame" />
          <div v-else class="empty-frame">未生成</div>
          <StatusTag :status="s.status" class="badge" />
        </div>
        <div class="shot-body">
          <div class="row"><span class="mono">{{ s.id }}</span><span class="muted">#{{ s.index }} · {{ s.duration }}s</span></div>
          <div class="action">{{ s.action }}</div>
          <div class="dialogue" v-if="s.dialogue">「{{ s.dialogue }}」</div>
          <div class="tag-row">
            <el-tag size="small" type="info">{{ s.shot_type }}</el-tag>
            <el-tag size="small" type="info">{{ s.camera_movement }}</el-tag>
            <el-tag size="small">次数 {{ s.attempt }}</el-tag>
            <el-tag size="small" type="warning">¥{{ s.cost.toFixed(3) }}</el-tag>
          </div>
          <div class="tag-row">
            <el-button size="small" @click="regen(s)">重生成</el-button>
            <el-button size="small" type="success" :disabled="!s.video_uri || s.status === 'APPROVED'" @click="approve(s)">人工通过</el-button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'
import StatusTag from '../components/StatusTag.vue'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const episodes = ref([])
const epId = ref('')
const shots = ref([])
const filter = ref('all')

const filtered = computed(() => (filter.value === 'all' ? shots.value : shots.value.filter((s) => s.status === filter.value)))

async function loadEpisodes() {
  if (!store.currentId) return
  epId.value = ''
  episodes.value = await api.episodes(store.currentId)
  if (episodes.value.length) epId.value = episodes.value[0].id
  await load()
}
async function load() {
  if (!epId.value) return
  shots.value = await api.episodeShots(epId.value)
}
async function runAll() {
  await api.runEpisode(epId.value, true)
  ElMessage.success('已投递本集生产')
}
async function regen(s) {
  await api.regenerateShot(s.id, { reason: '人工重新生成' })
  ElMessage.success(`已重生成 ${s.id}`)
}
async function approve(s) {
  await api.approveShot(s.id)
  ElMessage.success('已人工通过')
  load()
}
onMounted(loadEpisodes)
watch(() => store.currentId, loadEpisodes)
</script>

<style scoped>
.shot-card { background: #fff; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; display: flex; flex-direction: column; }
.frame-wrap { position: relative; }
.badge { position: absolute; top: 8px; right: 8px; }
.empty-frame { aspect-ratio: 9/16; display: grid; place-items: center; color: #9ca3af; background: #f3f4f6; }
.shot-body { padding: 10px 12px; font-size: 12px; }
.row { display: flex; justify-content: space-between; }
.action { margin: 6px 0; color: #374151; }
.dialogue { color: #92400e; }
</style>
