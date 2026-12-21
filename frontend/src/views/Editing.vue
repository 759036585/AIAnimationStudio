<template>
  <div class="page">
    <h2 class="page-title">剪辑中心</h2>
    <div class="page-desc">镜头排序、字幕、封面与成片输出。无 ffmpeg 时输出分镜预览包，绝不伪造 MP4</div>
    <div class="toolbar">
      <el-select v-model="epId" placeholder="选择剧集" style="width: 260px" @change="load">
        <el-option v-for="e in episodes" :key="e.id" :label="`${e.id} · ${e.title}`" :value="e.id" />
      </el-select>
      <div class="spacer" />
      <el-button size="small" @click="load">刷新</el-button>
      <el-button size="small" type="primary" :disabled="!epId" @click="render">重新合成</el-button>
      <el-button size="small" :disabled="!epId" @click="review">重新审核</el-button>
    </div>

    <div class="panel" v-if="detail">
      <div class="panel-head">
        <h3>{{ detail.episode.id }} · {{ detail.episode.title }}</h3>
        <StatusTag :status="detail.episode.status" />
      </div>
      <div v-if="!detail.render" class="empty-tip">尚未合成，等待全部镜头通过后自动触发</div>
      <div v-else class="edit-layout">
        <div class="preview">
          <iframe
            v-if="detail.render.output_uri?.endsWith('.html')"
            :src="detail.render.output_uri"
            style="width: 100%; height: 560px; border: 1px solid var(--border); border-radius: 10px"
          />
          <video v-else-if="detail.render.output_uri" :src="detail.render.output_uri" controls style="width: 100%; border-radius: 10px" />
        </div>
        <div class="side">
          <img v-if="detail.episode.cover_uri" :src="detail.episode.cover_uri" style="width: 100%; border-radius: 10px" />
          <div class="panel-head" style="margin-top: 14px"><h3>渲染报告</h3></div>
          <pre class="report">{{ pretty(detail.render.report) }}</pre>
          <div class="panel-head" style="margin-top: 14px"><h3>字幕（SRT）</h3></div>
          <pre class="report small">{{ srtPreview || '暂无字幕' }}</pre>
        </div>
      </div>
    </div>
    <el-empty v-else description="请选择剧集" />
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'
import StatusTag from '../components/StatusTag.vue'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const episodes = ref([])
const epId = ref('')
const detail = ref(null)
const srtPreview = ref('')

const pretty = (o) => JSON.stringify(o || {}, null, 2)

async function loadEpisodes() {
  if (!store.currentId) return
  epId.value = ''
  episodes.value = await api.episodes(store.currentId)
  if (episodes.value.length) epId.value = episodes.value[0].id
  await load()
}
async function load() {
  if (!epId.value) return
  detail.value = await api.episode(epId.value)
  srtPreview.value = ''
  if (detail.value.episode.subtitle_uri) {
    try {
      const r = await fetch(detail.value.episode.subtitle_uri)
      srtPreview.value = (await r.text()).slice(0, 1200)
    } catch (e) {
      srtPreview.value = '字幕读取失败'
    }
  }
}
async function render() {
  await api.rerender(epId.value)
  ElMessage.success('已投递合成任务')
}
async function review() {
  await api.rereview(epId.value)
  ElMessage.success('已投递审核任务')
}
onMounted(loadEpisodes)
watch(() => store.currentId, loadEpisodes)
</script>

<style scoped>
.edit-layout { display: grid; grid-template-columns: 1.3fr 1fr; gap: 18px; }
@media (max-width: 1100px) { .edit-layout { grid-template-columns: 1fr; } }
.report { background: #0f172a; color: #cbd5e1; border-radius: 8px; padding: 10px 12px; font-size: 11px; max-height: 220px; overflow: auto; font-family: Consolas, monospace; }
.report.small { max-height: 180px; }
</style>
