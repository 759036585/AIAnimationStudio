<template>
  <div class="stat">
    <div class="stat-label">{{ label }}</div>
    <div class="stat-value" :style="{ color }">{{ value }}</div>
    <div v-if="hint" class="stat-hint">{{ hint }}</div>
  </div>
</template>

<script setup>
defineProps({ label: String, value: [String, Number], hint: String, color: String })
</script>

<style scoped>
.stat { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }
.stat-label { font-size: 12px; color: var(--muted); }
.stat-value { font-size: 26px; font-weight: 650; margin-top: 6px; }
.stat-hint { font-size: 11px; color: var(--muted); margin-top: 4px; }
</style>
