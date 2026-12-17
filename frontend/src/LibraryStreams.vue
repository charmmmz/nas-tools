<script setup lang="ts">
import InlineReveal from './InlineReveal.vue'
import { computed, ref } from 'vue'
import { AudioLines, Captions, ChevronDown, ChevronRight, Languages, Mic, ScanLine } from '@lucide/vue'
import { audioMark, groupAudio, type Edition } from './library'
import { groupCaptions } from './subtitles'
import LibraryCaptionRow from './LibraryCaptionRow.vue'
import LibraryAudioRow from './LibraryAudioRow.vue'
import FormatMark from './FormatMark.vue'
import TrackMark from './TrackMark.vue'

const props = defineProps<{
  version: Edition
  canManage: boolean
  inferenceNote?: string
}>()
defineEmits<{ subtitles: [] }>()

const captions = computed(() => groupCaptions(props.version.subtitles))
const otherOpen = ref(!captions.value.main.length)
const captionCommentsOpen = ref(false)
const sections = computed(() => [
  { name: '其他语言', icon: Languages, rows: captions.value.other, open: otherOpen.value },
  { name: '评论字幕', icon: Mic, rows: captions.value.comments, open: captionCommentsOpen.value },
])
const video = computed(() => {
  const { codec, resolution, effect, range } = props.version
  const mark = effect && effect !== 'sdr' ? effect : undefined
  const label = [!mark && (range || (effect === 'sdr' && 'SDR')), codec, resolution === '4K' ? '2160p' : resolution]
    .filter(Boolean)
    .join(' · ')
  return { mark, label: label || (mark ? '' : '暂无信息') }
})
const audio = computed(() => groupAudio(props.version))
const primary = computed(() => audio.value.primary)
const summaryMark = computed(() => {
  if (audio.value.sections.length) return primary.value?.mark
  if (!props.version.inferred?.includes('audio')) return audioMark(props.version)
})
const canExpand = computed(() => audio.value.total > 0)
const hasCaptions = computed(
  () => !!(captions.value.main.length || captions.value.other.length || captions.value.comments.length),
)
const audioOpen = ref(true)
const subtitleOpen = ref(true)
function toggleCaptions(name: string) {
  const open = name === '其他语言' ? otherOpen : captionCommentsOpen
  open.value = !open.value
}
</script>

<template>
  <div class="lib-info">
    <div class="lib-row lib-video">
      <ScanLine />视频
      <span class="lib-track"> <FormatMark v-if="video.mark" :name="video.mark" />{{ video.label }} </span>
    </div>
    <small class="lib-detail-note" v-if="inferenceNote">推断项 · {{ inferenceNote }}</small>

    <button
      class="lib-row inline-toggle audio-header"
      :disabled="!canExpand"
      :aria-expanded="canExpand && audioOpen"
      @click="audioOpen = !audioOpen"
    >
      <AudioLines />音轨
      <span v-if="canExpand && (audioOpen || !primary)" class="audio-count">
        {{ audio.summary }}
      </span>
      <span v-else class="lib-track audio-summary">
        <small v-if="primary?.best" class="best">最佳</small>
        <small v-else-if="primary?.preferred">默认</small>
        <FormatMark v-if="summaryMark" :name="summaryMark" />
        <TrackMark v-else-if="primary?.codec" :codec="primary.codec" />
        <template v-else>{{ primary?.name || '暂无信息' }}</template>
        <span v-if="primary?.channels">{{ primary.channels }}</span>
      </span>
      <ChevronDown v-if="canExpand" />
    </button>
    <InlineReveal :open="audioOpen && canExpand">
      <div class="audio-sections">
        <small v-if="audio.unknownDefault" class="audio-unknown">未确定默认音轨</small>
        <section
          v-for="section in audio.sections"
          :key="section.rows[0].id"
          class="lib-track-list audio-section"
          :aria-label="section.title || '单条音轨'"
        >
          <div v-if="section.title" class="audio-heading">
            <strong>{{ section.title }}</strong><small>{{ section.rows.length }} 条</small>
          </div>
          <LibraryAudioRow
            v-for="track in section.rows"
            :key="track.id"
            :track="track"
            :single="!section.title"
          />
        </section>
        <div v-if="!audio.sections.length" class="lib-track-list audio-section">
          <div v-for="(title, i) in version.audio" :key="i" class="audio-legacy">{{ title }}</div>
        </div>
      </div>
    </InlineReveal>

    <button
      class="lib-row inline-toggle"
      :disabled="!hasCaptions && !canManage"
      :aria-expanded="hasCaptions ? subtitleOpen : undefined"
      :data-subtitles="canManage ? '' : undefined"
      @click="hasCaptions ? (subtitleOpen = !subtitleOpen) : $emit('subtitles')"
    >
      <Captions />字幕
      <span v-if="!hasCaptions || !subtitleOpen">{{ captions.summary }}</span>
      <ChevronDown v-if="hasCaptions" /><ChevronRight v-else-if="canManage" />
    </button>
    <InlineReveal :open="subtitleOpen && hasCaptions">
      <div class="lib-track-list">
        <LibraryCaptionRow v-for="row in captions.main" :key="row.name" :row="row" />
        <template v-for="group in sections" :key="group.name">
          <div v-if="group.rows.length" class="lib-track-section">
            <button class="inline-toggle" :aria-expanded="group.open" @click="toggleCaptions(group.name)">
              <component :is="group.icon" />{{ group.name }}<ChevronDown />
            </button>
            <InlineReveal :open="group.open">
              <LibraryCaptionRow v-for="row in group.rows" :key="row.name" :row="row" />
            </InlineReveal>
          </div>
        </template>
        <button v-if="canManage" class="lib-manage-tracks" @click="$emit('subtitles')">
          <Captions />字幕管理<ChevronRight />
        </button>
      </div>
    </InlineReveal>
  </div>
</template>

<style scoped>
.lib .audio-header[aria-expanded] > svg:last-child { margin-left: 0; }
.lib .audio-header > .audio-count, .audio-unknown {
  color: var(--quiet);
  font-weight: 400;
}
.audio-summary { justify-content: flex-end; flex-wrap: wrap; gap: 5px 8px; }
.audio-summary .best { color: var(--signal); }
.audio-summary :deep(.format-mark) { font-size: clamp(11px, 3.5cqw, 14px); }
.audio-sections { display: grid; gap: 9px; padding-bottom: 8px; }
.audio-unknown { text-align: right; font-size: 12px; }
.lib-track-list.audio-section {
  min-width: 0;
  margin: 0;
  padding-inline: clamp(10px, 3.8cqw, 14px);
  border-radius: 14px;
}
.audio-heading {
  display: flex;
  gap: 8px;
  align-items: baseline;
  font-size: 14px;
  padding: 12px 0 3px;
}
.audio-section .audio-heading + .lib-audio-row { border: 0; }
.audio-legacy { padding-block: 12px; user-select: text; }
</style>
