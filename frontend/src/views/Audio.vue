<template>
  <div class="page">
    <h2 class="page-title">音频管理</h2>
    <div class="page-desc">固定音色配音、情绪语气与镜头时长对齐</div>
    <div class="toolbar">
      <el-select v-model="epId" placeholder="选择剧集" style="width: 260px" @change="load">
        <el-option v-for="e in episodes" :key="e.id" :label="`${e.id} · ${e.title}`" :value="e.id" />
      </el-select>
      <el-tag type="info">配音镜头 {{ voiced }}/{{ shots.length }}</el-tag>
      <div class="spacer" /><el-button size="small" @click="load">刷新</el-button>
    </div>
    <div class="panel">
      <el-table :data="shots" size="small" height="calc(100vh - 240px)">
        <el-table-column prop="index" label="#" width="52" />
        <el-table-column prop="id" label="镜头" width="150" class-name="mono" />
        <el-table-column prop="speaker" label="角色" width="110" />
        <el-table-column prop="emotion" label="情绪" width="80" />
        <el-table-column prop="dialogue" label="对白" min-width="220" show-overflow-tooltip />
        <el-table-column label="试听" min-width="240">
          <template #default="{ row }">
            <audio v-if="row.audio_uri" :src="row.audio_uri" controls class="audio-el" />
            <span v-else class="muted">{{ row.dialogue ? '待生成' : '无对白（仅音效提示）' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="audio_cue" label="音效提示" width="160" show-overflow-tooltip />
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import api from '../api'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const episodes = ref([])
const epId = ref('')
const shots = ref([])
const voiced = computed(() => shots.value.filter((s) => s.audio_uri).length)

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
onMounted(loadEpisodes)
watch(() => store.currentId, loadEpisodes)
</script>
