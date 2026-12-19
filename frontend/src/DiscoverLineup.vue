<script setup lang="ts">
import FilmEntry from './FilmEntry.vue'
import FilmLayout from './FilmLayout.vue'
import { useFilmLayout } from './filmLayout'
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { ChevronRight, Heart, Play } from '@lucide/vue'
import { playLink, serverName, type Film, type Section } from './api'
import type { lineupView } from './discoverModel'

const props = defineProps<{
  section: Section
  lineup: ReturnType<typeof lineupView>
  full: boolean
  preview?: boolean
  saved: boolean
  busy: boolean
}>()
const emit = defineEmits<{ select: [film: Film]; details: [film: Film]; save: [] }>()
const root = ref<HTMLElement>()
const list = useFilmLayout('top-picks')

function choose(film: Film) {
  const current = film.key === props.lineup.current.key
  if (!current) emit('select', film)
  if (current || !list.value) emit('details', film)
}
function keys(e: KeyboardEvent) {
  if (!list.value || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return
  if (e.isComposing || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey ||
      document.querySelector('dialog[open]') || !root.value || root.value.getBoundingClientRect().bottom < 120) return
  if (e.target !== document.body && !root.value.contains(e.target as Node)) return
  e.preventDefault()
  const { visible, index } = props.lineup
  const step = e.key === 'ArrowLeft' ? -1 : 1
  emit('select', visible[(index + step + visible.length) % visible.length])
  if (e.target !== document.body)
    nextTick(() => root.value?.querySelector<HTMLButtonElement>('[aria-expanded="true"]')?.focus())
}
onMounted(() => { if (!props.preview) document.addEventListener('keydown', keys) })
onUnmounted(() => document.removeEventListener('keydown', keys))
</script>

<template>
  <section ref="root" class="picks" :aria-label="section.title">
    <div class="lineup-head">
      <h1 v-if="full">
        {{ section.title }} <small>共 {{ section.items.length }} 部</small>
      </h1>
      <h2 v-else>
        <RouterLink to="/discover?list=top_picks" :aria-label="section.title + '，查看全部 ' + section.items.length + ' 部电影'">
          <small>电影 <i></i> 共 {{ section.items.length }} 部</small>
          <span>{{ section.title }} <ChevronRight /></span>
        </RouterLink>
      </h2>
      <FilmLayout v-model="list" />
      <div class="controls" :class="{ 'in-row': list }">
        <button :aria-label="saved ? '取消收藏' : '收藏'" :title="saved ? '取消收藏' : '收藏'"
          :aria-pressed="saved" :disabled="busy" @click="emit('save')"><Heart /></button>
        <a v-if="playLink(lineup.current)" :href="playLink(lineup.current)" target="_blank" rel="noopener noreferrer"
           :aria-label="'打开 ' + serverName(lineup.current)" :title="'打开 ' + serverName(lineup.current)"><Play /></a>
      </div>
    </div>
    <div :class="{ 'film-cards': !list }">
      <FilmEntry v-for="(film, index) in lineup.visible" :key="film.key"
        :film="film" :number="index + 1" :active="index === lineup.index" featured ranked
        :cards="!list" :busy="busy" :saved="saved" @save="emit('save')"
        @click="choose(film)" />
    </div>
  </section>
</template>

<style scoped>
.picks {
  container-type: inline-size;
  font-variant-numeric: tabular-nums;
}
.lineup-head, .controls, h2 span, h2 small {
  display: flex;
  align-items: center;
}
.lineup-head {
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px;
  padding-bottom: 14px;
}
h1 { font-size: clamp(28px, 3.2vw, 41px); margin-block: 12px }
h1 small { font: 500 13px system-ui; letter-spacing: 0; white-space: nowrap }
h2 a { flex-direction: column; align-items: flex-start; font-weight: inherit; gap: 4px }
h2 span { gap: 5px }
h2 small { color: var(--signal); font: 600 12px/1.4 system-ui; letter-spacing: 1px; gap: 9px }
h2 i { width: 24px; height: 1px; background: currentColor }
.controls { color: var(--quiet) }
.controls :is(button, a) { width: 44px; height: 44px }
.controls [aria-pressed=true] svg { fill: var(--signal); color: var(--signal) }
.controls :disabled { opacity: .3; cursor: default }
.controls :is(a, button:enabled):hover { color: var(--signal) }
.film-layout { margin-left: auto; margin-right: 6px }
@container (min-width: 960px) {
  .lineup-head .controls.in-row { display: none }
  h2 { display: flex }
}
@container (max-width: 680px) { h2 { font-size: 23px } }
@container (max-width: 330px) {
  .lineup-head { padding-bottom: 6px }
  h1 { font-size: 24px }
}
</style>
