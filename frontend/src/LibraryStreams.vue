<script setup lang="ts">
import InlineReveal from './InlineReveal.vue'
import { computed, ref, watch } from 'vue'
import { AudioLines, Captions, ChevronDown, ChevronRight, Languages, Mic, ScanLine } from '@lucide/vue'
import { audioMark, groupAudio, type Edition } from './library'
import { groupCaptions } from './subtitles'
import LibraryCaptionRow from './LibraryCaptionRow.vue'
import LibraryAudioRow from './LibraryAudioRow.vue'
import FormatMark from './FormatMark.vue'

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
  if (primary.value) return primary.value.mark
  if (!props.version.inferred?.includes('audio')) return audioMark(props.version)
})
const canExpand = computed(() => !!primary.value)
const hasCaptions = computed(
  () => !!(captions.value.main.length || captions.value.other.length || captions.value.comments.length),
)
const audioOpen = ref(true)
const subtitleOpen = ref(true)
const commentsOpen = ref(false)
function toggleCaptions(name: string) {
  const open = name === '其他语言' ? otherOpen : captionCommentsOpen
  open.value = !open.value
}

// Share one tip across regular and commentary rows. Hover doesn't move keyboard focus.
const tipId = ref<number>()
const opened = ref<number>()
function dismissTip() {
  tipId.value = undefined
  opened.value = undefined
}
function toggleAudio() {
  dismissTip()
  audioOpen.value = !audioOpen.value
}
watch([tipId, opened], ([id, selected], _, cleanup) => {
  if (id === undefined && selected === undefined) return
  const controller = new AbortController()
  const options = { capture: true, signal: controller.signal }
  document.addEventListener(
    'keydown',
    (event) => {
      if (event.key !== 'Escape' || event.isComposing) return
      event.preventDefault()
      event.stopPropagation()
      dismissTip()
    },
    options,
  )
  document.addEventListener(
    'pointerdown',
    (event) => {
      if (!(event.target instanceof Element && event.target.closest('.lib-languages button'))) tipId.value = undefined
    },
    options,
  )
  window.addEventListener('blur', () => { tipId.value = undefined }, { signal: controller.signal })
  cleanup(() => controller.abort())
})
</script>

<template>
  <div class="lib-info">
    <div class="lib-row lib-video">
      <ScanLine />视频
      <span class="lib-track"> <FormatMark v-if="video.mark" :name="video.mark" />{{ video.label }} </span>
    </div>
    <small class="lib-detail-note" v-if="inferenceNote">推断项 · {{ inferenceNote }}</small>

    <button
      class="lib-row inline-toggle"
      :disabled="!canExpand"
      :aria-expanded="canExpand && audioOpen"
      @click="toggleAudio"
    >
      <AudioLines />音轨
      <small v-if="audioOpen && version.audio_tracks?.length && !primary?.preferred">未确定默认音轨</small>
      <span v-if="!canExpand || !audioOpen" class="lib-track">
        <FormatMark v-if="summaryMark" :name="summaryMark" />
        <template v-if="primary">
          {{ [!summaryMark && primary.codec, primary.name, primary.channels].filter(Boolean).join(' · ') }}
        </template>
        <template v-else-if="!summaryMark">暂无信息</template>
      </span>
      <ChevronDown v-if="canExpand" />
    </button>
    <InlineReveal :open="audioOpen && canExpand">
      <div class="lib-track-list">
        <LibraryAudioRow
          v-for="group in audio.groups"
          v-model:tip-id="tipId"
          v-model:opened="opened"
          :tracks="group"
          :key="group[0].id"
        />
        <div v-if="audio.comments.length" class="lib-track-section">
          <button class="inline-toggle" :aria-expanded="commentsOpen" @click="dismissTip(); commentsOpen = !commentsOpen">
            <Mic />评论音轨<small>{{ audio.comments.length }} 条</small><ChevronDown />
          </button>
          <InlineReveal :open="commentsOpen">
            <LibraryAudioRow
              v-for="track in audio.comments"
              v-model:tip-id="tipId"
              v-model:opened="opened"
              :tracks="[track]"
              :key="track.id"
            />
          </InlineReveal>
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
