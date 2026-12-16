<script setup lang="ts">
import InlineReveal from './InlineReveal.vue'
import { computed, ref, watch } from 'vue'
import { AudioLines, Captions, ChevronDown, ChevronRight, Languages, Mic, ScanLine } from '@lucide/vue'
import { audioMark, groupAudio, type Edition } from './library'
import { groupCaptions } from './subtitles'
import LibraryAudioRow from './LibraryAudioRow.vue'
import FormatMark from './FormatMark.vue'

const props = defineProps<{
  version: Edition
  canManage: boolean
  inferenceNote?: string
}>()
defineEmits<{ subtitles: [] }>()

const captions = computed(() => groupCaptions(props.version.subtitles))
const sections = computed(() => [
  { name: '其他语言', icon: Languages, rows: captions.value.other },
  { name: '评论字幕', icon: Mic, rows: captions.value.comments },
])
const video = computed(() => {
  const { codec, resolution, effect, range } = props.version
  const mark = effect && effect !== 'sdr' ? effect : undefined
  const label = [!mark && range, codec, resolution === '4K' ? '2160p' : resolution]
    .filter(Boolean)
    .join(' · ')
  return { mark, label: label || (mark ? '' : '暂无信息') }
})
const audio = computed(() => groupAudio(props.version))
const primary = computed(() => audio.value.primary)
const summaryMark = computed(() => (primary.value ? primary.value.mark : audioMark(props.version)))
const canExpand = computed(() => !!primary.value)
const hasCaptions = computed(
  () => !!(captions.value.main.length || captions.value.other.length || captions.value.comments.length),
)
const audioOpen = ref(true)
const subtitleOpen = ref(true)

// Share one tip across regular and commentary rows. Hover doesn't move keyboard focus.
const tipId = ref<number>()
function dismissTip() {
  tipId.value = undefined
}
function toggleAudio() {
  dismissTip()
  audioOpen.value = !audioOpen.value
}
watch(tipId, (id, _, cleanup) => {
  if (id === undefined) return
  const controller = new AbortController()
  const options = { capture: true, signal: controller.signal }
  document.addEventListener(
    'keydown',
    (event) => {
      if (event.key !== 'Escape' || event.isComposing) return
      event.preventDefault()
      dismissTip()
    },
    options,
  )
  document.addEventListener(
    'pointerdown',
    (event) => {
      if (!(event.target instanceof Element && event.target.closest('.lib-languages button'))) dismissTip()
    },
    options,
  )
  window.addEventListener('blur', dismissTip, { signal: controller.signal })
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
          :tracks="group"
          :key="group[0].id"
        />
        <details v-if="audio.comments.length">
          <summary @click="dismissTip">
            <Mic />评论音轨<small>{{ audio.comments.length }} 条</small><ChevronDown />
          </summary>
          <LibraryAudioRow
            v-for="track in audio.comments"
            v-model:tip-id="tipId"
            :tracks="[track]"
            :key="track.id"
          />
        </details>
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
        <div v-for="row in captions.main" :key="row.name" class="lib-caption-row">
          {{ row.name }}
          <span
            ><span v-for="detail in row.details" :key="detail">{{ detail }}</span></span
          >
        </div>
        <template v-for="group in sections" :key="group.name">
          <details v-if="group.rows.length" :open="!captions.main.length && group === sections[0]">
            <summary><component :is="group.icon" />{{ group.name }}<ChevronDown /></summary>
            <div v-for="row in group.rows" :key="row.name" class="lib-caption-row">
              {{ row.name }}<span>{{ row.details.join(' · ') }}</span>
            </div>
          </details>
        </template>
        <button v-if="canManage" class="lib-manage-tracks" @click="$emit('subtitles')">
          <Captions />字幕管理<ChevronRight />
        </button>
      </div>
    </InlineReveal>
  </div>
</template>
