<script setup lang="ts">
import { computed } from 'vue'
import { ArrowUpRight, ChevronDown, FileVideo, FolderOpen } from '@lucide/vue'
import { allowed, playLink, serverName, type Film } from './api'
import FilmListFormats from './FilmListFormats.vue'
import { editionFormats, type Edition } from './library'
import { streamPreferences } from './filmDetail'
import InlineReveal from './InlineReveal.vue'
import ProviderMark from './ProviderMark.vue'
import LibraryStreams from './LibraryStreams.vue'
import './library.css'

const props = defineProps<{
  film: Film
  versions: Edition[]
  index: number
  targetKey: string
  insideTab?: boolean
  managing?: boolean
  canManage?: boolean
}>()
// The library's “查看文件” shortcut opens this file without changing the saved preference.
const revealFile = defineModel<boolean>('files', { default: false })
const fileOpen = streamPreferences.section('file')
const files = computed(() => revealFile.value || fileOpen.value)
function toggleFile() {
  fileOpen.value = !files.value
  revealFile.value = false
}
const emit = defineEmits<{ select: [index: number]; subtitles: [] }>()
const active = computed(() => props.versions[props.index])
const options = computed(() => props.versions.map((v, i) => ({
  formats: editionFormats(v),
  description: [v.source, v.codec].filter(Boolean).join(' · ') || '版本 ' + (i + 1),
})))
const fileSummary = computed(() => {
  const v = active.value
  const source = props.versions.length === 1 ? v?.source : ''
  const inferredSource = source && v?.inference_note === '片源'
  return {
    label: [inferredSource ? source + '（推断）' : source, v?.size].filter(Boolean).join(' · '),
    note: inferredSource ? '' : v?.inference_note,
  }
})
</script>

<template>
  <div v-if="versions.length > 1" class="lib-versions">
    <button v-for="(v, i) in versions" :key="i" :aria-pressed="i === index" @click="emit('select', i)">
      <span class="lib-radio"></span>
      <span>
        <FilmListFormats :formats="options[i].formats" detail />
        <small>{{ options[i].description }}<template v-if="v.inference_note"> · 推断项 {{ v.inference_note }}</template></small>
      </span>
      <small>{{ v.size }}</small>
    </button>
  </div>
  <div v-if="managing" class="cc-file lib-flex">
    <FileVideo />{{ active.file || '未提供文件名' }}
  </div>
  <template v-else>
    <button
      class="lib-action lib-file-toggle inline-toggle"
      :aria-expanded="files"
      @click="toggleFile"
    >
      <FolderOpen />{{ versions.length === 1 && !insideTab ? '版本与文件' : '查看文件'
      }}<small>{{ fileSummary.label }}</small
      ><ChevronDown />
    </button>
    <InlineReveal :open="files">
      <div class="lib-path">
        <strong>{{ active.file || '未提供本地文件名' }}</strong>
        <small v-if="allowed('媒体整理') && active.folder">{{ active.folder }}</small>
        <a
          v-if="playLink({ ...film, media_server_url: active.url })"
          :href="active.url"
          target="_blank"
          rel="noopener noreferrer"
          ><ProviderMark :name="serverName(film)" />在 {{ serverName(film) }} 中打开条目<ArrowUpRight
        /></a>
      </div>
    </InlineReveal>
    <LibraryStreams
      :key="targetKey + ':' + index"
      :version="active"
      :inference-note="fileSummary.note"
      :can-manage="!!canManage"
      @subtitles="emit('subtitles')"
    />
  </template>
</template>
