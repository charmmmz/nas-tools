<script setup lang="ts">
import FormatMark from './FormatMark.vue'
import TrackMark from './TrackMark.vue'
import type { ListFormats } from './library'

defineProps<{ formats?: ListFormats; detail?: boolean }>()
</script>

<template>
  <span v-if="formats" class="list-formats" :class="{ detail }" :title="formats.label" role="img" :aria-label="formats.label">
    <template v-for="badge in formats.picture" :key="badge.mark || badge.text">
      <FormatMark :compact="!detail" v-if="badge.mark" :name="badge.mark" />
      <span v-else>{{ badge.text }}</span>
    </template>
    <span v-if="formats.audio || formats.codec" class="format-audio" :class="{ divided: formats.picture.length }">
      <FormatMark v-if="formats.audio" :compact="!detail" :name="formats.audio" />
      <TrackMark v-else-if="formats.codec" :codec="formats.codec" />
      <span v-if="formats.channels">{{ formats.channels }}</span>
    </span>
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
.list-formats.detail {
  align-items: center;
  font-size: inherit;
  gap: 6px 13px;
}
.format-audio {
  position: relative;
  display: inline-flex;
  align-items: inherit;
  gap: 5px;
  max-width: 100%;
  min-width: 0;
  overflow-wrap: anywhere;
}
.detail .divided::before { inset-inline-start: -12px; height: 1em; top: calc(50% - .5em); }
/* Align the visible letters on the baseline while allowing descenders below it. */
.list-formats:not(.detail) :deep(.format-mark) {
  position: relative;
  display: block;
  font-size: 0.91em;
  max-width: 100%;
  overflow: visible;
}
.list-formats:not(.detail) :deep(.format-mark > span) {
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
