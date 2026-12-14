<script setup lang="ts">
import { computed, ref, watch, nextTick, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowUpRight, Command, Search, ArrowUp, ArrowDown } from '@lucide/vue'
import { allowed, classic, request, session, title, subtitle, detailLink, type Film } from './api'
import { destinations, filmSearch, shortcuts } from './pages'
import Poster from './Poster.vue'

const props = defineProps<{ context?: Film }>()
const emit = defineEmits<{ close: []; theme: []; details: [item: Film] }>()
const router = useRouter()
const value = ref(''),
  cursor = ref(0),
  error = ref(''),
  loading = ref(false)
const word = computed(() => value.value.trim())
const source = ref(session.source)
try {
  const pref = localStorage.getItem('SearchSource')
  if (pref === 'tmdb' || pref === 'douban') source.value = pref
} catch {}
const results = ref<Film[]>([])
let timer: number
let controller: AbortController | undefined
function cancel() {
  clearTimeout(timer)
  controller?.abort()
}
watch([word, source], ([term, provider]) => {
  cancel()
  cursor.value = 0
  error.value = ''
  results.value = []
  loading.value = false
  if (!allowed('资源搜索') || term.startsWith('>') || term.length < 2) return
  loading.value = true
  const { signal } = (controller = new AbortController())
  timer = window.setTimeout(async () => {
    try {
      const data = await request<{ result: Film[] }>(
        'suggestions?' + new URLSearchParams({ q: term, source: provider }),
        signal,
      )
      if (!signal.aborted) {
        results.value = data.result
          .filter((i) => detailLink(i))
          .map((i) => ({ ...i, key: i.type + ':' + i.tmdbid }))
        cursor.value = 0
      }
    } catch (e) {
      if (!signal.aborted) error.value = (e as Error).message
    } finally {
      if (!signal.aborted) loading.value = false
    }
  }, 230)
})
onUnmounted(cancel)
type Choice = { name: string; sub: string; item?: Film; search?: boolean; run: () => void }
const choices = computed<Choice[]>(() => {
  const needle = word.value.replace(/^>/, '').trim().toLowerCase()
  const context = props.context
  const commands: Choice[] = [
    ...(context ? [{ name: '影片详情', sub: title(context), run: () => emit('details', context) }] : []),
    ...destinations.map((page) => ({
      name: page.name,
      sub: '前往页面',
      run: () => {
        emit('close')
        router.push(page.path)
      },
    })),
    {
      name: '切换明暗主题',
      sub: '外观',
      run: () => {
        emit('theme')
        emit('close')
      },
    },
    ...shortcuts.map(([, name, path]) => ({ name, sub: '原版', run: () => location.assign(classic(path)) })),
  ]
  const filtered = commands.filter((x) => (x.name + x.sub).toLowerCase().includes(needle))
  const items = results.value.map((item) => ({
    name: title(item),
    sub: [item.type === 'TV' ? '剧集' : '电影', item.year].filter(Boolean).join(' · '),
    item,
    run: () => emit('details', item),
  }))
  if (!filmSearch.visible || !word.value || word.value.startsWith('>')) return filtered
  const all: Choice = {
    name: '查看全部影视结果',
    sub: source.value === 'tmdb' ? 'TMDB' : '豆瓣',
    search: true,
    run: () => {
      emit('close')
      router.push({ path: filmSearch.path, query: { q: word.value, source: source.value } })
    },
  }
  return [all, ...items, ...filtered]
})
function key(e: KeyboardEvent) {
  if (e.isComposing || e.keyCode === 229) return
  if (e.key === 'Enter') {
    e.preventDefault()
    choices.value[cursor.value]?.run()
  }
  if (choices.value.length && ['ArrowDown', 'ArrowUp'].includes(e.key)) {
    e.preventDefault()
    cursor.value =
      (cursor.value + choices.value.length + (e.key === 'ArrowDown' ? 1 : -1)) % choices.value.length
    nextTick(() => document.querySelector('.hint.active')?.scrollIntoView({ block: 'nearest' }))
  }
}
</script>
<template>
  <div class="palette">
    <div class="query">
      <Search /><input
        v-model="value"
        type="search"
        maxlength="120"
        aria-label="搜索与命令"
        :placeholder="allowed('资源搜索') ? '搜索影片，或输入 > 查找命令' : '搜索页面和命令'"
        @keydown="key"
      />
      <button
        v-if="allowed('资源搜索')"
        class="provider"
        aria-label="切换来源"
        @click="source = source === 'tmdb' ? 'douban' : 'tmdb'"
      >
        {{ source === 'tmdb' ? 'TMDB' : '豆瓣' }}
      </button>
      <button aria-label="关闭搜索" @click="emit('close')"><kbd>esc</kbd></button>
    </div>
    <div class="matches">
      <p class="empty" v-if="loading || error || !choices.length" role="status">
        {{ loading ? '正在查找…' : error || '没有匹配的结果' }}
      </p>
      <button
        v-for="(choice, n) in choices"
        :key="choice.item?.key || choice.name"
        class="hint"
        :class="{ active: cursor === n }"
        @click="choice.run"
        @pointermove="cursor = n"
      >
        <Poster v-if="choice.item" :src="choice.item.image" /><Search v-else-if="choice.search" /><Command
          v-else
        />
        <strong>{{ choice.name }}</strong><small>{{ choice.sub }}</small
        ><ArrowUpRight />
      </button>
    </div>
    <div class="shortcuts"><ArrowUp /><ArrowDown /> 选择 <kbd>Enter</kbd> 打开</div>
  </div>
</template>
