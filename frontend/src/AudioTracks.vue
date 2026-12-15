<script setup lang="ts">
import type { Version } from './filmDetail'
defineProps<{ version: Version }>()
</script>

<template>
  <div class="tracks" v-if="version.audio_tracks?.length">
    <span v-if="!version.default_audio" class="note">默认音轨未标注</span>
    <div v-for="track in version.audio_tracks" :key="track.id" :title="version.audio[track.id]">
      <strong v-if="track.is_default">默认</strong>
      <strong v-if="track.is_best" class="best">最佳</strong>
      {{ track.label }}
    </div>
  </div>
  <span v-else>{{ version.audio.join(' · ') || '暂无信息' }}</span>
</template>

<style scoped>
.tracks {
  display: grid;
  gap: 7px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}
.note {
  color: var(--quiet);
}
strong {
  border: 1px solid currentColor;
  padding: 1px 5px;
  font-size: 11px;
  font-weight: 600;
  border-radius: 5px;
  margin-right: 5px;
  white-space: nowrap;
}
.best {
  color: var(--signal);
}
</style>
