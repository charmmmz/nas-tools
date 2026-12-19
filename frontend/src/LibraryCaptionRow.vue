<script setup lang="ts">
import { streamPreferences } from './filmDetail'
import { ChevronDown } from '@lucide/vue'
import type { Caption } from './subtitles'
import InlineReveal from './InlineReveal.vue'

const props = defineProps<{
  row: { name: string; details: string[]; tracks: Caption[] }
  preferenceKey: string
}>()
const open = streamPreferences.section(() => props.preferenceKey)
</script>

<template>
  <div>
    <button class="lib-caption-row inline-toggle" :aria-expanded="open" @click="open = !open">
      {{ row.name }}
      <span><span v-for="detail in row.details" :key="detail">{{ detail }}</span></span>
      <ChevronDown />
    </button>
    <InlineReveal :open="open">
      <div class="sources">
        <div v-for="(track, i) in row.tracks" :key="i">
          {{ track.label }} · {{ track.external ? '外挂' : '内嵌' }}
        </div>
      </div>
    </InlineReveal>
  </div>
</template>

<style scoped>
.sources {
  padding: 0 14px 10px;
  font-size: 12px;
  color: var(--quiet);
  user-select: text;
}
.lib-caption-row > span { margin-left: auto; }
</style>
