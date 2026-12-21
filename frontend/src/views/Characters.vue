<template>
  <div class="page">
    <h2 class="page-title">人物资产</h2>
    <div class="page-desc">跨 50 集复用的角色视觉资产与固定音色，锁定后不可被 Agent 静默覆盖</div>
    <div class="toolbar">
      <el-button @click="load">刷新</el-button>
      <el-tag type="info">共 {{ list.length }} 个角色</el-tag>
    </div>
    <el-empty v-if="!list.length" description="尚未生成角色资产（需先完成前期策划）" />
    <div class="card-grid">
      <div v-for="c in list" :key="c.id" class="char-card">
        <img :src="c.ref_image_uri" class="char-img" />
        <div class="char-body">
          <div class="row"><b>{{ c.name }}</b><el-tag size="small">{{ roleName(c.role) }}</el-tag></div>
          <div class="muted mono">{{ c.id }}</div>
          <div class="row" style="margin-top: 6px">
            <span class="muted">音色</span><span class="mono">{{ c.voice_id }}</span>
          </div>
          <el-collapse>
            <el-collapse-item title="查看设定" name="1">
              <div class="kv"><span>外貌</span><span>{{ c.profile?.appearance }}</span></div>
              <div class="kv"><span>服装</span><span>{{ c.profile?.costume }}</span></div>
              <div class="kv"><span>性格</span><span>{{ c.profile?.personality }}</span></div>
              <div class="kv"><span>提示词</span><span class="mono small">{{ c.prompt }}</span></div>
            </el-collapse-item>
          </el-collapse>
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
const ROLE = { protagonist: '主角', antagonist: '反派', female_lead: '女主', companion: '伙伴', supporting: '配角' }
const roleName = (r) => ROLE[r] || r

async function load() {
  if (!store.currentId) return
  list.value = await api.characters(store.currentId)
}
onMounted(load)
watch(() => store.currentId, load)
</script>

<style scoped>
.card-grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); }
.char-card { background: #fff; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
.char-img { width: 100%; aspect-ratio: 3/4; object-fit: cover; background: #0b1020; }
.char-body { padding: 12px 14px; }
.row { display: flex; justify-content: space-between; align-items: center; font-size: 14px; }
.kv { display: flex; gap: 8px; font-size: 12px; margin: 3px 0; }
.kv span:first-child { color: var(--muted); width: 44px; flex: none; }
.small { font-size: 11px; word-break: break-all; }
</style>
