<template>
  <el-tag size="small" :type="type" effect="light">{{ status }}</el-tag>
</template>

<script setup>
import { computed } from 'vue'
const props = defineProps({ status: { type: String, default: 'PENDING' } })
const MAP = {
  COMPLETED: 'success', APPROVED: 'success', PASS: 'success', RUNNING: 'primary',
  GENERATING: 'primary', PRODUCING: 'primary', RENDERING: 'primary', REVIEWING: 'warning',
  PENDING: 'info', DRAFT: 'info', SCRIPT: 'info', STORYBOARD: 'info',
  REWORK: 'warning', RETRY_WAIT: 'warning', PAUSED: 'warning', MANUAL_REVIEW: 'warning',
  FAILED: 'danger', REJECTED: 'danger', CANCELLED: 'info', GENERATED: 'primary',
}
const type = computed(() => MAP[props.status] || 'info')
</script>
