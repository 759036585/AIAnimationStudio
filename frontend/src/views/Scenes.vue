<template>
  <div class="page">
    <h2 class="page-title">场景资产</h2>
    <div class="page-desc">统一美术风格、可跨集复用的场景与道具</div>
    <div class="toolbar"><el-button @click="load">刷新</el-button><el-tag type="info">共 {{ list.length }} 个场景</el-tag></div>
    <el-empty v-if="!list.length" description="尚未生成场景资产" />
    <div class="card-grid">
      <div v-for="s in list" :key="s.id" class="scene-card">
        <img :src="s.ref_image_uri" class="scene-img" />
        <div class="scene-body">
          <div class="row"><b>{{ s.name }}</b><span class="muted mono">{{ s.id }}</span></div>
          <div class="muted" style="margin-top: 6px">{{ s.description }}</div>
          <div class="tag-row">
            <el-tag size="small" type="warning">{{ s.lighting }}</el-tag>
            <el-tag v-for="p in s.props" :key="p" size="small" type="info">{{ p }}</el-tag>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import api from '../api'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const list = ref([])
async function load() {
  if (!store.currentId) return
  list.value = await api.scenes(store.currentId)
}
onMounted(load)
watch(() => store.currentId, load)
</script>

<style scoped>
.card-grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); }
.scene-card { background: #fff; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
.scene-img { width: 100%; aspect-ratio: 16/9; object-fit: cover; background: #0b1020; }
.scene-body { padding: 12px 14px; }
.row { display: flex; justify-content: space-between; align-items: center; }
</style>
