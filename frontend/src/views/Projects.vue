<template>
  <div class="page">
    <h2 class="page-title">项目管理</h2>
    <div class="page-desc">创建漫剧项目，配置集数、时长、画幅与预算</div>

    <div class="toolbar">
      <el-button type="primary" @click="dialog = true"><el-icon><Plus /></el-icon>新建项目</el-button>
      <el-button @click="reload">刷新</el-button>
    </div>

    <div class="panel">
      <el-table :data="store.projects" size="default">
        <el-table-column prop="name" label="项目" min-width="200">
          <template #default="{ row }">
            <div style="font-weight: 600">{{ row.name }}</div>
            <div class="muted">{{ row.genre }} · {{ row.aspect_ratio }} · {{ row.episode_count }} 集</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="110">
          <template #default="{ row }"><StatusTag :status="row.status" /></template>
        </el-table-column>
        <el-table-column label="剧集进度" width="140">
          <template #default="{ row }">{{ row.episodes_completed }} / {{ row.episodes_created }} 集</template>
        </el-table-column>
        <el-table-column label="预算" width="180">
          <template #default="{ row }">
            <el-progress
              :percentage="row.budget_total ? Math.min(100, Math.round((row.budget_spent / row.budget_total) * 100)) : 0"
              :stroke-width="8"
            />
            <div class="muted">¥{{ row.budget_spent.toFixed(2) }} / ¥{{ row.budget_total }}</div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" align="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="select(row)">进入</el-button>
            <el-button link size="small" @click="start(row)">启动前期</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="dialog" title="新建漫剧项目" width="620px">
      <el-form :model="form" label-width="96px">
        <el-form-item label="项目名称"><el-input v-model="form.name" placeholder="例如：灵枢纪元" /></el-form-item>
        <el-form-item label="故事梗概"><el-input v-model="form.logline" type="textarea" :rows="3" /></el-form-item>
        <el-form-item label="题材"><el-select v-model="form.genre" style="width: 100%">
          <el-option v-for="g in genres" :key="g" :label="g" :value="g" />
        </el-select></el-form-item>
        <el-form-item label="目标受众"><el-input v-model="form.audience" /></el-form-item>
        <el-form-item label="视觉风格"><el-input v-model="form.visual_style" /></el-form-item>
        <el-form-item label="画幅">
          <el-radio-group v-model="form.aspect_ratio">
            <el-radio-button value="9:16">9:16 竖屏</el-radio-button>
            <el-radio-button value="16:9">16:9 横屏</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="集数"><el-input-number v-model="form.episode_count" :min="1" :max="200" /></el-form-item>
        <el-form-item label="单集时长"><el-input-number v-model="form.episode_duration" :min="30" :max="900" :step="30" /> <span class="muted" style="margin-left: 8px">秒</span></el-form-item>
        <el-form-item label="单集镜头"><el-input-number v-model="form.shots_per_episode" :min="6" :max="80" /></el-form-item>
        <el-form-item label="总预算"><el-input-number v-model="form.budget_total" :min="0" :step="100" /> <span class="muted" style="margin-left: 8px">元</span></el-form-item>
        <el-form-item label="创建后">
          <el-checkbox v-model="form.auto_start">立即启动前期策划</el-checkbox>
          <el-input-number v-if="form.auto_start" v-model="form.initial_episodes" :min="0" :max="20" size="small" style="margin-left: 10px" />
          <span v-if="form.auto_start" class="muted" style="margin-left: 6px">集自动生产</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="create">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import StatusTag from '../components/StatusTag.vue'
import { useProjectStore } from '../stores/project'

const store = useProjectStore()
const router = useRouter()
const dialog = ref(false)
const saving = ref(false)
const genres = ['东方玄幻', '都市异能', '科幻未来', '悬疑推理', '热血少年', '古风言情', '末日废土']

const form = reactive({
  name: '',
  logline: '',
  genre: '东方玄幻',
  audience: '18-35 岁',
  visual_style: '3D 动画，电影级光影',
  aspect_ratio: '9:16',
  episode_count: 50,
  episode_duration: 180,
  shots_per_episode: 24,
  budget_total: 5000,
  auto_start: true,
  initial_episodes: 1,
})

async function reload() {
  await store.loadProjects()
}
function select(row) {
  store.select(row.id)
  router.push('/')
}
async function start(row) {
  store.select(row.id)
  await api.bootstrap(row.id)
  ElMessage.success('已启动前期策划')
  await store.loadProjects()
}
async function create() {
  if (!form.name.trim()) return ElMessage.warning('请填写项目名称')
  saving.value = true
  try {
    const p = await api.createProject({ ...form })
    ElMessage.success('项目已创建')
    dialog.value = false
    await store.loadProjects()
    store.select(p.id)
    router.push('/')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}
</script>
