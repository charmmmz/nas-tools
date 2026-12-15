<script setup lang="ts">
import { ref } from 'vue'
import type { AudioRow } from './library'
import FormatMark from './FormatMark.vue'

defineProps<{ tracks: AudioRow[] }>()
const tip = ref<AudioRow>()
function reveal(event: MouseEvent, track: AudioRow) {
  if (event.currentTarget instanceof HTMLButtonElement) event.currentTarget.focus({ preventScroll: true })
  tip.value = track
}
function hide(track: AudioRow) {
  if (tip.value === track) tip.value = undefined
}
function dismiss(event: KeyboardEvent) {
  if (!tip.value) return
  event.stopPropagation()
  tip.value = undefined
}
function note(track: AudioRow) {
  const status = [track.preferred && '默认', track.best && '最佳'].filter(Boolean).join(' · ')
  return [track.title, track.detail !== track.title && track.detail, status].filter(Boolean).join('\n')
}
</script>

<template>
  <div class="lib-audio-row" :class="{ grouped: tracks.length > 1 }">
    <div class="lib-languages">
      <button
        v-for="track in tracks"
        :key="track.id"
        type="button"
        :aria-label="track.name + '，' + note(track)"
        @pointerenter="$event.pointerType === 'mouse' && (tip = track)"
        @pointerleave="$event.pointerType === 'mouse' && hide(track)"
        @focus="tip = track"
        @click="reveal($event, track)"
        @blur="hide(track)"
        @keydown.esc="dismiss"
      >
        {{ track.name }}
        <small v-if="track.preferred">默认</small>
        <small v-else-if="track.best">最佳</small>
      </button>
    </div>
    <FormatMark v-if="tracks[0].mark" :name="tracks[0].mark" />
    <span v-else class="lib-plain-codec">{{ tracks[0].codec }}</span>
    <span class="lib-channels">{{ tracks[0].channels }}</span>
    <small v-if="tracks[0].commentary" class="lib-comment-title">{{ tracks[0].title }}</small>
    <span v-if="tip" class="lib-track-tip" aria-hidden="true">{{ note(tip) }}</span>
  </div>
</template>

<style scoped>
.lib-audio-row {
  display: grid;
  position: relative;
  grid-template-columns: minmax(0, 1fr) auto max-content;
  align-items: center;
  column-gap: 16px;
  min-height: 45px;
  padding: 0 14px;
}
.lib-languages {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0 8px;
}
.lib-languages button {
  min-height: 44px;
  gap: 7px;
  overflow-wrap: anywhere;
}
.lib-languages button + button::before {
  content: '·';
  color: var(--quiet);
}
.lib-languages small {
  color: var(--signal);
  font-size: 11px;
  white-space: nowrap;
}
.lib-audio-row .format-mark {
  font-size: 15px;
}
.lib-channels {
  min-width: 30px;
  text-align: right;
  white-space: nowrap;
}
.lib-plain-codec {
  color: var(--quiet);
  max-width: 26cqw;
}
.lib-comment-title {
  grid-column: 1 / -1;
  margin: -4px 0 11px;
}
.lib-track-tip {
  position: absolute;
  inset: auto 4px calc(100% - 2px);
  z-index: 3;
  padding: 8px 12px;
  background: var(--ink);
  color: var(--paper);
  font-size: 12px;
  line-height: 1.55;
  border-radius: 9px;
  white-space: pre-line;
  pointer-events: none;
  box-shadow: 0 4px 12px #0002;
}
@media (hover: hover) {
  .lib-languages button:hover {
    color: var(--signal);
  }
}
@media (pointer: coarse) {
  .lib-languages button {
    min-width: 44px;
    justify-content: flex-start;
  }
}
@container edition (max-width: 490px) {
  .lib-audio-row {
    column-gap: 9px;
    padding-inline: 10px;
  }
  .lib-audio-row.grouped {
    padding-block: 4px 11px;
  }
  .grouped .lib-languages {
    grid-column: 1 / -1;
    gap: 0 4px;
  }
  .grouped .lib-languages + * {
    grid-column: 2;
  }
  .grouped .lib-languages button {
    min-width: 44px;
    justify-content: flex-start;
  }
  .grouped .lib-languages button::before {
    display: none;
  }
  .lib-channels {
    min-width: 24px;
  }
  .lib-audio-row :is(.fmt-thdatmos, .fmt-ddpatmos) {
    font-size: min(15px, 3.85cqw);
  }
}
@container edition (max-width: 346px) {
  .lib-languages button,
  .lib-channels {
    gap: 4px;
    font-size: 12px;
  }
  .lib-audio-row {
    padding-inline: 8px;
    column-gap: 6px;
  }
}
</style>
