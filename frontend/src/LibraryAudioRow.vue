<script setup lang="ts">
import TrackMark from './TrackMark.vue'
import { computed } from 'vue'
import { AudioWaveform, ChevronDown } from '@lucide/vue'
import { audioLanguages, type AudioRow } from './library'
import InlineReveal from './InlineReveal.vue'
import FormatMark from './FormatMark.vue'

const props = defineProps<{ tracks: AudioRow[] }>()
const spec = computed(() => props.tracks[0])
const tipId = defineModel<number>('tipId')
const languages = computed(() => audioLanguages(props.tracks))
const tip = computed(() => languages.value.find(group => group.id === tipId.value))
const opened = defineModel<number>('opened')
function focus(event: FocusEvent, id: number) {
  if (event.currentTarget instanceof HTMLElement && event.currentTarget.matches(':focus-visible')) {
    tipId.value = id
  }
}
function reveal(id: number) {
  tipId.value = undefined
  opened.value = opened.value === id ? undefined : id
}
function hide(id: number) {
  if (tipId.value === id) tipId.value = undefined
}
function note(track: AudioRow) {
  const status = [track.preferred && '默认', track.best && '最佳'].filter(Boolean).join(' · ')
  const quality = track.lossless && !track.detail?.includes('无损') && '无损'
  const rate = track.bitrate && !/bps/i.test(track.detail) && (track.bitrate >= 1e6
    ? (track.bitrate / 1e6).toFixed(2) + ' Mbps' : Math.round(track.bitrate / 1000) + ' kbps')
  return [track.title, status, track.detail !== track.title && track.detail, quality, rate].filter(Boolean).join(' · ')
}
</script>

<template>
  <div class="lib-audio-row">
    <div class="lib-languages">
      <button
        v-for="group in languages"
        :key="group.id"
        type="button"
        :aria-label="group.name + '，' + group.rows.map(note).join('；')"
        class="inline-toggle"
        :aria-expanded="opened === group.id"
        @pointerenter="$event.pointerType === 'mouse' && (tipId = group.id)"
        @pointerleave="$event.pointerType === 'mouse' && hide(group.id)"
        @focus="focus($event, group.id)"
        @click="reveal(group.id)"
        @blur="hide(group.id)"
      >
        {{ group.name }}<span v-if="group.rows.length > 1" class="lib-count-label">×{{ group.rows.length }}</span>
        <small v-if="group.preferred">默认</small>
        <small v-else-if="group.best">最佳</small>
        <ChevronDown v-if="group.rows.length > 1" />
      </button>
    </div>
    <span class="lib-audio-spec">
      <span class="lib-audio-format">
        <FormatMark v-if="spec.mark" :name="spec.mark" />
        <TrackMark v-else :codec="spec.codec" />
      </span>
      <span v-if="spec.lossless" class="lib-lossless" role="img" aria-label="无损音频" title="无损音频">
        <AudioWaveform />
      </span>
      <span class="lib-channels" :class="{ wide: spec.channels.length > 3 }">{{ spec.channels }}</span>
    </span>
    <small v-if="spec.commentary" class="lib-comment-title">{{ spec.title }}</small>
    <span v-if="tip && tip.id !== opened" class="lib-track-tip" aria-hidden="true">
      <span v-for="row in tip.rows" :key="row.id">{{ note(row) }}</span>
    </span>
    <InlineReveal v-for="group in languages" :key="group.id" :open="opened === group.id">
      <div class="lib-audio-notes">
        <div v-for="row in group.rows" :key="row.id">{{ note(row) }}</div>
      </div>
    </InlineReveal>
  </div>
</template>

<style scoped>
.lib-audio-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  position: relative;
  align-items: center;
  column-gap: 16px;
  min-height: 45px;
  padding: 0 14px;
}
/* Let the languages wrap in their column, without pushing the format down. */
.lib-audio-row > .inline-reveal, .lib-comment-title {
  grid-column: 1 / -1;
}
.lib-audio-notes {
  padding-bottom: 10px;
  color: var(--quiet);
  font-size: 12px;
  user-select: text;
}
.lib-audio-notes > * + *, .lib-track-tip > * + * {
  margin-top: 6px;
}
.lib-track-tip > span {
  display: block;
}
.lib-count-label {
  color: var(--quiet);
  font-size: 0.9em;
  white-space: nowrap;
}
.lib-audio-spec {
  display: grid;
  grid-template-columns: auto 18px var(--channel-width, var(--column, 30px));
  column-gap: inherit;
  align-items: center;
  margin-left: auto;
  min-height: 36px;
}
.lib-languages {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0 8px;
}
.lib-languages button {
  min-height: 44px;
  gap: 2px 5px;
  flex-wrap: wrap;
  justify-content: flex-start;
  min-width: 0;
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
.lib-audio-format {
  display: flex;
  align-items: center;
  font-size: 15px;
}
.lib-lossless {
  justify-self: center;
  color: var(--quiet);
  display: flex;
}
.lib-channels {
  grid-column: 3;
  text-align: right;
  white-space: nowrap;
}
.lib-audio-format :deep(.lib-plain-codec) { max-width: 26cqw; }
.lib-comment-title {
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
  .lib-languages button:hover, .lib-languages button[aria-expanded="true"] {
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
    --column: 24px;
    column-gap: 9px;
    padding-inline: 10px;
  }
  .lib-audio-row :deep(:is(.fmt-thdatmos, .fmt-ddpatmos)) {
    font-size: min(15px, 3.65cqw);
  }
}
@container edition (max-width: 346px) {
  .lib-languages button,
  .lib-channels {
    gap: 4px;
    font-size: 12px;
  }
  .lib-audio-row {
    --column: 20px;
    padding-inline: 8px;
    column-gap: 5px;
  }
}
@container edition (max-width: 260px) {
  .lib-audio-row {
    grid-template-columns: minmax(0, 1fr);
  }
  .lib-audio-spec {
    justify-self: end;
  }
}
</style>
