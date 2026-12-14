<script setup lang="ts">
import { Info, Star } from '@lucide/vue'
import type { Candidate } from './resourceScore'
defineProps<{ item: Candidate; best?: number }>()
</script>

<template>
  <button
    class="grade"
    :class="{ star: best === item.id && !item.issues.length, pending: item.issues.length }"
    :aria-label="
      item.title + ' 推荐分 ' + item.grade + (item.issues.length ? '，播放方式待确认' : '') + '，查看依据'
    "
  >
    <Info v-if="item.issues.length" /><Star v-else-if="best === item.id" fill="currentColor" />{{
      item.grade
    }}
  </button>
</template>
<style scoped>
.grade {
  min-height: 42px;
  min-width: 44px;
  padding-inline: 4px;
  font-weight: 650;
  font-size: 16px;
  gap: 5px;
  font-variant-numeric: tabular-nums;
}
.grade svg {
  width: 15px;
  height: 15px;
}
.grade.pending svg,
.grade:hover,
.star {
  color: var(--signal);
}
</style>
