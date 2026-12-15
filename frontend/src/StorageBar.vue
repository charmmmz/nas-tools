<script setup lang="ts">
defineProps<{ used: number; total: number }>()
</script>

<template>
  <progress :value="used" :max="total || 1" />
</template>

<style scoped>
progress {
  appearance: none;
  height: 7px;
  overflow: hidden;
  border: none;
  border-radius: 20px;
  background: var(--wash);
  accent-color: var(--signal);
}
progress::-webkit-progress-bar {
  background: var(--wash);
}
progress::-webkit-progress-value {
  background: var(--signal);
  border-radius: 20px;
}
progress::-moz-progress-bar {
  background: var(--signal);
}
</style>
