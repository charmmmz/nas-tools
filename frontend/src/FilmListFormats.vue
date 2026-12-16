<script setup lang="ts">
import FormatMark from './FormatMark.vue'
import type { ListFormats } from './library'

defineProps<{ formats: ListFormats }>()
</script>

<template>
  <span class="list-formats" :title="formats.label" role="img" :aria-label="formats.label">
    <template v-for="badge in formats.picture" :key="badge.mark || badge.text">
      <FormatMark v-if="badge.mark" :name="badge.mark" />
      <span v-else>{{ badge.text }}</span>
    </template>
    <FormatMark v-if="formats.audio" :name="formats.audio" :class="{ divided: formats.picture.length }" />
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
/* The 12.02-unit cap line is the baseline. Let descenders extend below it. */
.list-formats :deep(.format-mark) {
  position: relative;
  display: block;
  font-size: 0.91em;
  height: 0.768em;
  max-width: 100%;
  transform: none;
  overflow: visible;
}
.list-formats :deep(.format-mark > span) {
  position: absolute;
  top: 0;
  height: 1em;
}
/* The DTS:X lettering occupies 20 × 5.31 units in its 24-unit square. */
.list-formats :deep(.fmt-dtsx) {
  width: 2.89em;
}
.list-formats :deep(.fmt-dtsx > span) {
  width: 120%;
  height: 3.47em;
  left: -10%;
  top: -1.31em;
}
.list-formats :deep(.fmt-imax) {
  margin-block: 0.87em;
}
.list-formats :deep(.fmt-ma) {
  margin-block: 0.5em;
}
.list-formats :deep(.fmt-imax > span),
.list-formats :deep(.fmt-ma > span) {
  height: 2.5em;
  top: -0.866em;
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
