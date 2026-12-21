<template>
  <div class="page">
    <h2 class="page-title">剧本管理</h2>
    <div class="page-desc">50 集分集剧本及版本，可追溯每次生成与审核结果</div>
    <div class="split">
      <div class="panel list">
        <el-input v-model="kw" placeholder="搜索集号/标题" size="small" clearable style="margin-bottom: 10px" />
        <div
          v-for="ep in filtered"
          :key="ep.id"
          class="ep-item"
          :class="{ active: ep.id === currentId }"
          @click="select(ep.id)"
        >
          <div class="row"><b>{{ ep.id }}</b><StatusTag :status="ep.status" /></div>
          <div class="muted ellipsis">{{ ep.title }}</div>
        </div>
      </div>
      <div class="panel detail">
        <div v-if="!detail" class="empty-tip">选择左侧剧集查看剧本</div>
        <template v-else>
          <div class="panel-head">
            <h3>{{ detail.episode.id }} · {{ detail.episode.title }}</h3>
            <div class="tag-row" style="margin: 0">
              <el-tag v-if="script" size="small">v{{ script.version }}</el-tag>
              <StatusTag v-if="script" :status="script.status" />
            </div>
          </div>
          <el-alert v-if="outline" :title="outline.core_conflict" type="info" :closable="false" style="margin-bottom: 12px" />
          <div v-if="!script" class="empty-tip">该集尚未生成剧本，请先在生产流中投递</div>
          <el-timeline v-else>
            <el-timeline-item v-for="sc in script.scenes" :key="sc.scene_id" :timestamp="`${sc.location} · ${sc.time} · ${sc.duration}s`" placement="top">
              <div class="scene-card">
                <div class="muted mono">{{ sc.scene_id }}</div>
                <div style="margin: 6px 0">{{ sc.actions }}</div>
                <div v-for="(d, i) in sc.dialogue" :key="i" class="dialogue">
                  <b>{{ d.speaker }}</b>（{{ d.emotion }}）：「{{ d.line }}」
                </div>
              </div>
            </el-timeline-item>
          </el-timeline>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import api from '../api'
import StatusTag from '../components/StatusTag.vue'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const episodes = ref([])
const detail = ref(null)
const currentId = ref('')
const kw = ref('')

const filtered = computed(() =>
  episodes.value.filter((e) => !kw.value || e.id.includes(kw.value) || (e.title || '').includes(kw.value))
)
const script = computed(() => detail.value?.scripts?.[0] || null)
const outline = computed(() => detail.value?.episode?.outline || null)

async function loadList() {
  if (!store.currentId) return
  currentId.value = ''
  detail.value = null
  episodes.value = await api.episodes(store.currentId)
  if (!currentId.value && episodes.value.length) select(episodes.value[0].id)
}
async function select(id) {
  currentId.value = id
  detail.value = await api.episode(id)
}
onMounted(loadList)
watch(() => store.currentId, loadList)
</script>

<style scoped>
.split { display: grid; grid-template-columns: 260px 1fr; gap: 16px; }
.list { max-height: calc(100vh - 190px); overflow-y: auto; }
.ep-item { padding: 8px; border-radius: 8px; cursor: pointer; border: 1px solid transparent; }
.ep-item:hover { background: #f3f6ff; }
.ep-item.active { background: #eef2ff; border-color: #c7d2fe; }
.row { display: flex; justify-content: space-between; align-items: center; font-size: 13px; }
.ellipsis { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12px; }
.scene-card { background: #f9fafb; border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; }
.dialogue { font-size: 13px; margin: 4px 0; }
</style>
