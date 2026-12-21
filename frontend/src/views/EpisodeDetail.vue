<template>
  <div class="page" v-if="data">
    <div class="toolbar">
      <el-button link @click="$router.back()"><el-icon><ArrowLeft /></el-icon>返回</el-button>
      <h2 class="page-title" style="margin: 0">{{ data.episode.id }} · {{ data.episode.title }}</h2>
      <StatusTag :status="data.episode.status" />
      <div class="spacer" />
      <el-button size="small" type="primary" @click="run">生产/续跑</el-button>
      <el-button size="small" @click="rerender">重新合成</el-button>
      <el-button size="small" @click="rereview">重新审核</el-button>
    </div>

    <div class="stat-grid">
      <StatCard label="镜头数" :value="data.stats.shots" :hint="`已通过 ${data.stats.approved}`" />
      <StatCard label="总时长" :value="`${data.stats.duration}s`" :hint="`目标 ${data.episode.duration_target}s`" />
      <StatCard label="本集成本" :value="`¥${data.stats.cost.toFixed(2)}`" />
      <StatCard label="失败镜头" :value="data.stats.failed" color="#dc2626" />
    </div>

    <div class="panel" style="margin-top: 16px">
      <el-tabs v-model="tab">
        <el-tab-pane label="剧本" name="script">
          <div v-if="!script" class="empty-tip">暂无剧本</div>
          <div v-else>
            <div class="toolbar">
              <span class="muted">版本 v{{ script.version }} · {{ script.status }} · 总时长 {{ script.meta?.total_duration || '-' }}s</span>
            </div>
            <el-timeline>
              <el-timeline-item v-for="sc in script.scenes" :key="sc.scene_id" :timestamp="`${sc.location} · ${sc.time}`" placement="top">
                <div class="scene-card">
                  <div class="muted mono">{{ sc.scene_id }} · {{ sc.duration }}s</div>
                  <div style="margin: 6px 0">{{ sc.actions }}</div>
                  <div v-for="(d, i) in sc.dialogue" :key="i" class="dialogue">
                    <b>{{ d.speaker }}</b>（{{ d.emotion }}）：「{{ d.line }}」
                  </div>
                  <div class="tag-row">
                    <el-tag size="small" type="info">镜头建议：{{ sc.shot_suggestion }}</el-tag>
                    <el-tag size="small" type="info">音频：{{ sc.audio_suggestion }}</el-tag>
                  </div>
                </div>
              </el-timeline-item>
            </el-timeline>
          </div>
        </el-tab-pane>

        <el-tab-pane label="分镜镜头" name="shots">
          <el-table :data="data.shots" size="small" height="460">
            <el-table-column prop="index" label="#" width="56" />
            <el-table-column prop="id" label="镜头" width="140" class-name="mono" />
            <el-table-column label="画面" width="90">
              <template #default="{ row }">
                <img v-if="row.video_uri" :src="row.video_uri" style="width: 48px; border-radius: 4px" />
              </template>
            </el-table-column>
            <el-table-column prop="duration" label="时长" width="70" />
            <el-table-column prop="action" label="动作" min-width="200" show-overflow-tooltip />
            <el-table-column prop="dialogue" label="对白" min-width="160" show-overflow-tooltip />
            <el-table-column label="状态" width="100">
              <template #default="{ row }"><StatusTag :status="row.status" /></template>
            </el-table-column>
            <el-table-column label="操作" width="100" align="right">
              <template #default="{ row }">
                <el-button link size="small" type="primary" @click="regen(row)">重生成</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="质检报告" name="quality">
          <el-table :data="data.reports" size="small" height="460">
            <el-table-column prop="target_type" label="对象" width="100" />
            <el-table-column prop="target_id" label="目标" min-width="160" class-name="mono" />
            <el-table-column prop="score" label="评分" width="80" />
            <el-table-column label="结论" width="90">
              <template #default="{ row }"><StatusTag :status="row.status" /></template>
            </el-table-column>
            <el-table-column label="问题" min-width="260">
              <template #default="{ row }">
                <div v-if="!row.issues.length" class="muted">无</div>
                <div v-for="(i, idx) in row.issues" :key="idx" class="issue-line">
                  <el-tag size="small" :type="severityType(i.severity)">{{ i.severity }}</el-tag>
                  {{ i.description }}
                </div>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="成片" name="output">
          <div v-if="!data.render" class="empty-tip">尚未合成</div>
          <div v-else>
            <el-alert
              v-if="data.render.report?.note"
              :title="data.render.report.note"
              type="info"
              :closable="false"
              show-icon
            />
            <div style="display: flex; gap: 20px; margin-top: 14px; flex-wrap: wrap">
              <div style="width: 220px">
                <img v-if="data.episode.cover_uri" :src="data.episode.cover_uri" style="width: 100%; border-radius: 10px" />
                <div class="muted" style="margin-top: 6px">封面</div>
              </div>
              <div style="flex: 1; min-width: 320px">
                <iframe
                  v-if="data.render.output_uri?.endsWith('.html')"
                  :src="data.render.output_uri"
                  style="width: 100%; height: 520px; border: 1px solid var(--border); border-radius: 10px"
                />
                <video v-else-if="data.render.output_uri" :src="data.render.output_uri" controls style="width: 100%; border-radius: 10px" />
                <div class="tag-row">
                  <el-tag>字幕：{{ data.episode.subtitle_uri || '无' }}</el-tag>
                  <el-tag>渲染模式：{{ data.render.report?.mode }}</el-tag>
                  <el-tag>ffmpeg：{{ data.render.report?.ffmpeg ? '可用' : '不可用' }}</el-tag>
                </div>
                <template v-if="data.publish">
                  <h4 style="margin: 16px 0 6px">发布素材包</h4>
                  <div><b>{{ data.publish.title }}</b></div>
                  <div class="muted" style="margin: 6px 0">{{ data.publish.description }}</div>
                  <div class="tag-row">
                    <el-tag v-for="h in data.publish.hashtags" :key="h" size="small">{{ h }}</el-tag>
                  </div>
                  <el-alert
                    title="发布需人工确认授权，系统不会自动对外发布"
                    type="warning"
                    :closable="false"
                    show-icon
                    style="margin-top: 10px"
                  />
                </template>
              </div>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import StatCard from '../components/StatCard.vue'
import StatusTag from '../components/StatusTag.vue'

const route = useRoute()
const data = ref(null)
const tab = ref('script')
const script = computed(() => data.value?.scripts?.[0] || null)
let timer = null

async function load() {
  data.value = await api.episode(route.params.id)
}
function severityType(s) {
  return { critical: 'danger', major: 'warning', minor: 'info' }[s] || 'info'
}
async function run() {
  await api.runEpisode(route.params.id, true)
  ElMessage.success('已投递生产任务')
}
async function rerender() {
  await api.rerender(route.params.id)
  ElMessage.success('已投递合成任务')
}
async function rereview() {
  await api.rereview(route.params.id)
  ElMessage.success('已投递审核任务')
}
async function regen(row) {
  await api.regenerateShot(row.id, { reason: '人工重新生成' })
  ElMessage.success(`已重新生成 ${row.id}`)
  load()
}

onMounted(() => {
  load()
  timer = setInterval(load, 5000)
})
onUnmounted(() => clearInterval(timer))
watch(() => route.params.id, load)
</script>

<style scoped>
.scene-card { background: #f9fafb; border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; }
.dialogue { font-size: 13px; margin: 4px 0; color: #111827; }
.issue-line { font-size: 12px; margin: 4px 0; display: flex; gap: 6px; align-items: center; }
</style>
