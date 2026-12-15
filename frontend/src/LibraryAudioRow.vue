<script setup lang="ts">
import { markURL } from './providerMarks'
import { computed } from 'vue'
import type { AudioRow } from './library'
import FormatMark from './FormatMark.vue'

const props = defineProps<{ tracks: AudioRow[] }>()
// These codec marks belong only to the expanded track list.
const codecIcons = import.meta.glob<string>('./assets/formats/tracks/*.svg', {
  eager: true,
  import: 'default',
  query: '?url',
})
const spec = computed(() => props.tracks[0])
const codecId = computed(() => spec.value.codec.toLowerCase())
const codecIcon = computed(() => codecIcons[`./assets/formats/tracks/${codecId.value}.svg`])
const tipId = defineModel<number>('tipId')
const tip = computed(() => props.tracks.find((track) => track.id === tipId.value))
function focus(event: FocusEvent, id: number) {
  if (event.currentTarget instanceof HTMLElement && event.currentTarget.matches(':focus-visible')) {
    tipId.value = id
  }
}
function reveal(event: MouseEvent, id: number) {
  // Mouse hover already opened the tip before the click. A second tap toggles it off.
  const mouse = event instanceof PointerEvent && event.pointerType === 'mouse'
  tipId.value = !mouse && tipId.value === id ? undefined : id
}
function hide(id: number) {
  if (tipId.value === id) tipId.value = undefined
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
        @pointerenter="$event.pointerType === 'mouse' && (tipId = track.id)"
        @pointerleave="$event.pointerType === 'mouse' && hide(track.id)"
        @focus="focus($event, track.id)"
        @click="reveal($event, track.id)"
        @blur="hide(track.id)"
      >
        {{ track.name }}
        <small v-if="track.preferred">默认</small>
        <small v-else-if="track.best">最佳</small>
      </button>
    </div>
    <span class="lib-audio-spec">
      <span class="lib-audio-format">
        <FormatMark v-if="spec.mark" :name="spec.mark" />
        <span
          v-else-if="codecIcon"
          class="lib-codec-icon"
          :class="'fmt-' + codecId"
          role="img"
          :aria-label="spec.codec"
          :style="{ '--mask': markURL(codecIcon) }"
        />
        <span v-else class="lib-plain-codec">{{ spec.codec }}</span>
      </span>
      <small v-if="spec.lossless" class="lib-lossless">无损</small>
      <span class="lib-channels" :class="{ wide: spec.channels.length > 3 }">{{ spec.channels }}</span>
    </span>
    <small v-if="spec.commentary" class="lib-comment-title">{{ spec.title }}</small>
    <span v-if="tip" class="lib-track-tip" aria-hidden="true">{{ note(tip) }}</span>
  </div>
</template>

<style scoped>
.lib-audio-row {
  display: flex;
  flex-wrap: wrap;
  position: relative;
  align-items: center;
  column-gap: 16px;
  min-height: 45px;
  padding: 0 14px;
}
/* Keep all three columns together when a long language name needs its own line. */
.lib-audio-spec {
  display: grid;
  grid-template-columns: auto var(--quality-width, 28px) var(--channel-width, 30px);
  column-gap: inherit;
  align-items: center;
  margin-left: auto;
  min-height: 36px;
}
.lib-track-list:has(.lib-channels.wide) .lib-audio-row {
  --channel-width: 4.25em;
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
.lib-audio-format {
  display: flex;
  align-items: center;
  font-size: 15px;
}
.lib-lossless {
  justify-self: center;
  color: var(--quiet);
  font-size: 11.5px;
  white-space: nowrap;
}
.lib-codec-icon {
  display: block;
  height: 1em;
  background-color: var(--mark-ink);
  -webkit-mask: var(--mask) center / contain no-repeat;
  mask: var(--mask) center / contain no-repeat;
  transform: translateY(-0.065em);
}
.fmt-aac {
  width: 4.12em;
}
.fmt-flac {
  width: 3.1em;
  transform: translateY(-0.08em);
}
.fmt-pcm {
  width: 4.02em;
}
.fmt-opus {
  width: 2.96em;
  transform: translateY(-0.025em);
}
.fmt-mp3 {
  width: 2.49em;
  transform: translateY(-0.09em);
}
.lib-channels {
  grid-column: 3;
  text-align: right;
  white-space: nowrap;
}
.lib-plain-codec {
  color: var(--quiet);
  font-size: 13px;
  max-width: 26cqw;
}
.lib-comment-title {
  flex-basis: 100%;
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
    --channel-width: 24px;
    column-gap: 9px;
    padding-inline: 10px;
  }
  .grouped .lib-languages {
    flex-basis: 100%;
    gap: 0 4px;
  }
  .grouped .lib-languages button {
    min-width: 44px;
    justify-content: flex-start;
  }
  .grouped .lib-languages button::before {
    display: none;
  }
  .lib-audio-row :is(.fmt-thdatmos, .fmt-ddpatmos) {
    font-size: min(15px, 3.75cqw);
  }
}
@container edition (max-width: 346px) {
  .lib-languages button,
  .lib-channels {
    gap: 4px;
    font-size: 12px;
  }
  .lib-audio-row {
    --quality-width: 26px;
    --channel-width: 20px;
    padding-inline: 8px;
    column-gap: 5px;
  }
}
</style>
