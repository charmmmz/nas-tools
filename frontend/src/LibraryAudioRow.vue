<script setup lang="ts">
import { computed, ref } from 'vue'
import { ChevronDown } from '@lucide/vue'
import { losslessAspect } from './formatMetrics'
import { markName, type AudioRow } from './library'
import FormatMark from './FormatMark.vue'
import InlineReveal from './InlineReveal.vue'
import TrackMark from './TrackMark.vue'

const props = defineProps<{ track: AudioRow; single: boolean }>()
const expanded = ref(false)
function close(event: KeyboardEvent) {
  if (!expanded.value) return
  event.stopPropagation()
  expanded.value = false
}
const note = computed(() => {
  const t = props.track
  const rate = t.bitrate && t.bitrate > 0
    ? (t.bitrate >= 1e6 ? (t.bitrate / 1e6).toFixed(2) + ' Mbps' : Math.round(t.bitrate / 1000) + ' kbps')
    : t.detail?.match(/[\d.]+\s*[mk]bps/i)?.[0]
  const quality = [t.lossless && '无损', rate].filter(Boolean).join(' · ')
  const format = [t.codec, t.spatial && t.spatial !== t.codec && t.spatial].filter(Boolean).join(' · ')
  const title = t.title || format || t.detail || t.name
  const label = [
    !t.commentary && t.name, t.mix, t.title, format || markName(t.mark), t.channels, t.best && '最佳', t.preferred && '默认', quality,
  ].filter(Boolean).join('，')
  return { title, quality, label }
})
</script>

<template>
  <div class="lib-audio-row">
    <button
      type="button"
      class="inline-toggle audio-mix"
      :class="{ single, combined: track.best && track.preferred }"
      :aria-label="note.label"
      :aria-expanded="expanded"
      :title="expanded ? undefined : note.label"
      @click="expanded = !expanded"
      @keydown.esc="close"
    >
      <span class="audio-leading">
        <span v-if="single" class="audio-language">{{ track.name }}</span>
        <span v-if="track.mark || track.codec" class="lib-audio-format">
          <FormatMark v-if="track.mark" :name="track.mark" />
          <TrackMark v-else :codec="track.codec" />
        </span>
        <small v-if="!single && track.mix">{{ track.mix }}</small>
        <small v-else-if="!single && !track.codec">{{ track.title || track.detail || track.name }}</small>
      </span>
      <span v-if="track.best || track.preferred" class="audio-status">
        <span v-if="track.best" class="best">最佳</span>
        <span v-if="track.preferred">默认</span>
      </span>
      <span v-if="track.lossless" class="lib-lossless" role="img" aria-label="无损音频" title="无损音频" />
      <span class="lib-channels" :class="{ wide: track.channels.length > 3 }">{{ track.channels }}</span>
      <ChevronDown aria-hidden="true" />
    </button>
    <InlineReveal :open="expanded">
      <div class="lib-audio-notes">
        <span>{{ note.title }}</span>
        <span v-if="note.quality">{{ note.quality }}</span>
      </div>
    </InlineReveal>
  </div>
</template>

<style scoped>
.lib-audio-row + .lib-audio-row {
  border-top: 1px solid var(--line);
}
.lib-audio-row button.audio-mix {
  --wave-height: 12px;
  --status: 28px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) var(--status) calc(var(--wave-height) * v-bind(losslessAspect)) var(--channel-width, 26px) 14px;
  align-items: center;
  column-gap: 9px;
  width: 100%;
  min-height: 46px;
  padding: 6px 0;
  border-radius: 0;
  color: var(--ink);
  font-size: 14px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}
.audio-leading {
  display: flex;
  align-items: center;
  gap: 5px 10px;
  flex-wrap: wrap;
  min-width: 0;
  overflow-wrap: anywhere;
}
.single .audio-leading {
  justify-content: space-between;
}
.single:not(:has(.audio-status)) .audio-leading {
  grid-column: 1 / 3;
}
.lib-audio-format {
  display: flex;
  align-items: center;
  font-size: clamp(11px, 3.6cqw, 15px);
  max-width: 100%;
}
.lib-audio-format :deep(.fmt-flac) {
  margin-left: -.32em;
}
.audio-leading small {
  color: var(--quiet);
  font-size: 13px;
}
.audio-status {
  grid-column: 2;
  text-align: center;
  font-size: 12px;
  color: var(--quiet);
  white-space: nowrap;
}
.audio-status span { display: block; }
.audio-status .best { color: var(--signal); }
.lib-lossless {
  grid-column: 3;
  height: var(--wave-height);
  background-color: var(--mark-ink);
  -webkit-mask: url('./assets/formats/indicators/lossless.svg') center / contain no-repeat;
  mask: url('./assets/formats/indicators/lossless.svg') center / contain no-repeat;
}
.lib-channels {
  grid-column: 4;
  text-align: right;
  font-weight: 400;
  white-space: nowrap;
}
.lib-audio-row .audio-mix > svg {
  grid-column: 5;
  width: 14px;
  height: 14px;
  color: var(--quiet);
}
.audio-mix:is(:hover, :focus-visible, [aria-expanded='true']) > svg { color: var(--signal); }
.lib-audio-notes {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 4px 12px;
  padding-bottom: 12px;
  color: var(--quiet);
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
  user-select: text;
}
.lib-audio-notes > span + span { white-space: nowrap; }
@container edition (max-width: 350px) {
  .lib-audio-row button.audio-mix {
    --status: 25px;
    column-gap: 5px;
    font-size: 13px;
  }
  .audio-leading { column-gap: 6px; }
  .audio-leading small { font-size: 12px; }
}
@container edition (min-width: 255px) and (max-width: 324px) {
  .lib-audio-row button.single:has(.audio-status) {
    --status: auto;
    grid-template-rows: auto auto;
    row-gap: 0;
    line-height: 1.2;
  }
  .single:has(.audio-status) .audio-leading { display: contents; }
  .single:has(.audio-status) .lib-audio-format { grid-area: 1 / 2 / 3; }
  .single:has(.audio-status) .audio-language { grid-area: 1 / 1; align-self: end; }
  .single .audio-status { grid-area: 2 / 1; text-align: left; align-self: start; }
  .single.combined .audio-status { display: flex; gap: 3px; font-size: 11px; }
  .single.combined .lib-audio-format { font-size: 10.5px; }
  .single:has(.audio-status) :is(.lib-lossless, .lib-channels, svg) { grid-row: 1 / 3; }
}
@container edition (max-width: 254px) {
  .lib-audio-row button.audio-mix .audio-leading { grid-column: 1 / -1; }
  .lib-audio-row button.audio-mix { row-gap: 4px; }
  .lib-audio-format { font-size: min(11px, 6cqw); }
}
</style>
