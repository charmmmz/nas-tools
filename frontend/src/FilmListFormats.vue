<script setup lang="ts">
import FormatMark from './FormatMark.vue'
import type { ListFormats } from './library'

defineProps<{ formats: ListFormats }>()
</script>

<template>
  <span class="list-formats" :title="formats.label" role="img" :aria-label="formats.label">
    <template v-for="badge in formats.picture" :key="badge.mark || badge.text">
      <FormatMark compact v-if="badge.mark" :name="badge.mark" />
      <span v-else>{{ badge.text }}</span>
    </template>
    <FormatMark compact v-if="formats.audio" :name="formats.audio" :class="{ divided: formats.picture.length }" />
  </span>
</template>

<style scoped>
.list-formats {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 5px 9px;
  min-width: 0;
  overflow: clip;
  padding-block: 3px;
  color: var(--mark-ink);
  font: 600 12px/1.12 -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif;
  letter-spacing: -0.15px;
}
/* Align the visible letters on the baseline while allowing descenders below it. */
.list-formats :deep(.format-mark) {
  position: relative;
  display: block;
  font-size: 0.91em;
  max-width: 100%;
  overflow: visible;
}
.list-formats :deep(.format-mark > span) {
  position: absolute;
  top: var(--format-top);
  left: calc((100% - var(--format-zoom)) / 2);
}
/* At the beginning of a wrapped line the divider falls outside the row. */
.list-formats > :has(+ .divided) {
  margin-inline-end: 9px;
}
.divided::before {
  content: '';
  position: absolute;
  inset-inline-start: -10px;
  top: calc(50% - 5px);
  height: 10px;
  border-inline-start: 1px solid var(--quiet);
  opacity: 0.45;
}
</style>
