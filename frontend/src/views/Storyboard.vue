<template>
  <div class="page">
    <h2 class="page-title">分镜管理</h2>
    <div class="page-desc">镜头脚本、时长、运镜与资产引用，审核通过后才进入视频生产</div>
    <div class="toolbar">
      <el-select v-model="epId" placeholder="选择剧集" style="width: 260px" @change="load">
        <el-option v-for="e in episodes" :key="e.id" :label="`${e.id} · ${e.title}`" :value="e.id" />
      </el-select>
      <el-tag type="info">{{ shots.length }} 个镜头</el-tag>
      <el-tag>总时长 {{ totalDuration }}s</el-tag>
      <div class="spacer" />
      <el-button size="small" @click="load">刷新</el-button>
      <el-button size="small" type="primary" @click="openEpisode">查看单集</el-button>
    </div>
    <div class="panel">
      <el-table :data="shots" size="small" height="calc(100vh - 250px)">
        <el-table-column prop="index" label="#" width="52" />
        <el-table-column prop="id" label="镜头 ID" width="150" class-name="mono" />
        <el-table-column label="预览" width="80">
          <template #default="{ row }"><img v-if="row.video_uri" :src="row.video_uri" style="width: 44px; border-radius: 4px" /></template>
        </el-table-column>
        <el-table-column prop="duration" label="时长" width="66" />
        <el-table-column prop="shot_type" label="景别" width="110" />
        <el-table-column prop="camera_movement" label="运镜" width="130" />
        <el-table-column prop="action" label="动作" min-width="220" show-overflow-tooltip />
        <el-table-column prop="dialogue" label="对白" min-width="160" show-overflow-tooltip />
        <el-table-column label="引用资产" width="150">
          <template #default="{ row }">
            <el-tag v-for="r in row.reference_assets" :key="r" size="small" type="info" style="margin: 1px">{{ r }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }"><StatusTag :status="row.status" /></template>
        </el-table-column>
        <el-table-column label="操作" width="90" align="right">
          <template #default="{ row }"><el-button link size="small" @click="edit(row)">编辑</el-button></template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="dialog" title="编辑镜头" width="620px">
      <el-form v-if="editing" :model="editing" label-width="90px">
        <el-form-item label="动作"><el-input v-model="editing.action" type="textarea" :rows="3" /></el-form-item>
        <el-form-item label="对白"><el-input v-model="editing.dialogue" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="视觉提示"><el-input v-model="editing.visual_prompt" type="textarea" :rows="4" /></el-form-item>
        <el-form-item label="时长"><el-input-number v-model="editing.duration" :min="1" :max="15" :step="0.5" /></el-form-item>
        <el-form-item label="运镜">
          <el-select v-model="editing.camera_movement">
            <el-option v-for="m in moves" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import StatusTag from '../components/StatusTag.vue'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const router = useRouter()
const episodes = ref([])
const epId = ref('')
const shots = ref([])
const dialog = ref(false)
const editing = ref(null)
const moves = ['static', 'slow_push_in', 'pan_left', 'pan_right', 'dolly_out', 'handheld', 'crane_up']

const totalDuration = computed(() => shots.value.reduce((a, s) => a + s.duration, 0).toFixed(1))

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
function openEpisode() {
  if (epId.value) router.push(`/episodes/${epId.value}`)
}
function edit(row) {
  editing.value = { ...row }
  dialog.value = true
}
async function save() {
  await api.updateShot(editing.value.id, {
    action: editing.value.action,
    dialogue: editing.value.dialogue,
    visual_prompt: editing.value.visual_prompt,
    duration: editing.value.duration,
    camera_movement: editing.value.camera_movement,
  })
  ElMessage.success('已保存')
  dialog.value = false
  load()
}
onMounted(loadEpisodes)
watch(() => store.currentId, loadEpisodes)
</script>
