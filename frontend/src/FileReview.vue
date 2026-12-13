<script setup lang="ts">
import { ref, computed, watch, onUnmounted } from 'vue'
import { ArrowUpRight, ArrowRight, Search, ChevronRight } from '@lucide/vue'
import { allowed, classic, request, type Film, type UnknownFile } from './api'
import Poster from './Poster.vue'

type Preview = {
  title: string
  year?: string
  destination: string
  conflict?: string
  ticket?: string
}
const props = defineProps<{ file: UnknownFile }>()
const emit = defineEmits<{ handoff: [] }>()
const term = ref('')
const candidates = ref<Film[]>([])
const movie = ref<Film>()
const plan = ref<Preview>()
const pending = ref(false)
const message = ref('')
let controller: AbortController | undefined
function cancel() {
  controller?.abort()
  pending.value = false
  plan.value = undefined
  movie.value = undefined
  message.value = ''
}
watch(term, () => {
  cancel()
  candidates.value = []
})
onUnmounted(cancel)
async function lookup(item?: Film) {
  cancel()
  movie.value = item
  if (!item) candidates.value = []
  const { signal } = (controller = new AbortController())
  pending.value = true
  try {
    if (item) {
      const { id, path, to, sync_mode } = props.file
      const result = await request<Preview>('unknown/preview', signal, {
        id,
        path,
        to,
        sync_mode,
        tmdbid: item.tmdbid,
      })
      if (!signal.aborted) plan.value = result
    } else {
      const params = new URLSearchParams({ source: 'tmdb', q: term.value.trim() })
      const data = await request<{ result: Film[] }>('suggestions?' + params, signal)
      if (signal.aborted) return
      candidates.value = data.result.filter((i) => i.type === 'MOV' && /^[1-9]\d*$/.test(String(i.tmdbid)))
      if (!candidates.value.length) message.value = '没找到电影。试试原片名，或在原版核对剧集。'
    }
  } catch (e) {
    if (!signal.aborted) message.value = (e as Error).message
  } finally {
    if (!signal.aborted) pending.value = false
  }
}
const link = computed(() => {
  const params = new URLSearchParams({ focus: String(props.file.id) })
  if (plan.value?.ticket) params.set('preview', plan.value.ticket)
  return classic('unidentification?' + params)
})
</script>

<template>
  <section class="check-file">
    <h2>核对文件</h2>
    <p>{{ ['来源', file.sync_mode].filter(Boolean).join(' · ') }}</p>
    <code>{{ file.path }}</code>
    <p>{{ plan ? '预计生成的影片文件' : '目标目录' }}</p>
    <code>{{ plan?.destination || file.to || '由整理规则决定' }}</code>
    <template v-if="allowed('资源搜索')">
      <form class="library-filter" role="search" @submit.prevent="lookup()">
        <Search />
        <input
          type="search"
          v-model="term"
          maxlength="120"
          placeholder="输入片名查找电影"
          aria-label="输入片名查找电影"
        />
        <button aria-label="查找电影" :disabled="term.trim().length < 2 || pending"><ArrowRight /></button>
      </form>
      <p role="status" v-if="pending">{{ movie ? '正在核对目标文件…' : '正在查找电影…' }}</p>
      <p role="alert" v-if="message">{{ message }}</p>
      <div v-if="movie" class="choice hint">
        <Poster :src="movie.image" />
        <span>
          <strong>{{ plan?.title || movie.title }}</strong>
          <small>{{ plan?.year || movie.year }} · 电影 · TMDB {{ movie.tmdbid }}</small>
        </span>
        <button class="link" @click="cancel">重选</button>
      </div>
      <div v-else-if="candidates.length" class="candidates">
        <button v-for="entry in candidates" :key="entry.tmdbid" class="hint" @click="lookup(entry)">
          <Poster :src="entry.image" />
          <span
            ><strong>{{ entry.title }}</strong>
            <small>{{ entry.year }} · 电影 · TMDB {{ entry.tmdbid }}</small>
          </span>
          <ChevronRight />
        </button>
      </div>
    </template>
    <template v-if="plan?.conflict">
      <p role="alert">已有同名文件，原版手动整理可能覆盖它。请重新选择影片或核对现有文件。</p>
      <code>{{ plan.conflict }}</code>
    </template>
    <template v-else-if="!pending">
      <p v-if="plan">仅预览主影片。打开原版后请再次检查整理方式、字幕及覆盖范围，再确认执行。</p>
      <p v-else>单个电影文件可先预览。剧集、目录和原盘请在原版核对。</p>
      <a class="primary" :href="link" target="_blank" rel="noopener noreferrer" @click="emit('handoff')">
        {{ plan?.ticket ? '带到原版确认' : '在原版核对' }} <ArrowUpRight />
      </a>
    </template>
  </section>
</template>
