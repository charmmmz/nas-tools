<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { ArrowUpRight, ChevronRight, Heart, Play } from '@lucide/vue'
import { previewBackdrop } from './artwork'
import { playLink, serverName, subtitle, title, type Film, type Section } from './api'
import type { lineupView } from './discoverModel'
import { isVisibleRating, ratingLabel } from './providerMarks'
import Poster from './Poster.vue'

const props = defineProps<{
  section: Section
  lineup: ReturnType<typeof lineupView>
  full: boolean
  preview?: boolean
  saved: boolean
  busy: boolean
}>()
const emit = defineEmits<{ select: [film: Film]; details: []; save: [] }>()
const root = ref<HTMLElement>()
const number = (n: number) => String(n + 1).padStart(2, '0')

function facts(film: Film) {
  return [film.year, film.genres?.[0], film.runtime_minutes ? film.runtime_minutes + ' 分钟' : '']
    .filter(Boolean).join(' · ')
}

function reveal(event: Event) {
  const image = event.currentTarget as HTMLImageElement
  // Some servers return the primary poster even for a missing backdrop.
  if (image.naturalWidth > image.naturalHeight) image.classList.add('ready')
}

function keys(e: KeyboardEvent) {
  if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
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
      <div class="controls">
        <button :aria-label="saved ? '取消收藏' : '收藏'" :title="saved ? '取消收藏' : '收藏'"
          :aria-pressed="saved" :disabled="busy" @click="emit('save')"><Heart /></button>
        <a v-if="playLink(lineup.current)" :href="playLink(lineup.current)" target="_blank" rel="noopener noreferrer"
           :aria-label="'打开 ' + serverName(lineup.current)" :title="'打开 ' + serverName(lineup.current)"><Play /></a>
      </div>
    </div>
    <div class="rows">
      <button v-for="(film, i) in lineup.visible" :key="film.key" class="pick"
        :aria-expanded="film.key === lineup.current.key"
        :aria-label="[number(i), title(film), facts(film), film.key === lineup.current.key ? '查看详情' : '展开影片'].join('，')"
        @click="film.key === lineup.current.key ? emit('details') : emit('select', film)">
        <span class="still" aria-hidden="true">
          <img v-if="previewBackdrop(film)" :key="previewBackdrop(film)" :src="previewBackdrop(film)" alt="" decoding="async"
            :fetchpriority="film.key === lineup.current.key ? 'high' : 'low'" @load="reveal" />
        </span>
        <em class="rank">{{ number(i) }}</em>
        <!-- Each layout has a fixed title origin. Fade one out before revealing the other. -->
        <span v-for="layout in ['compact', 'expanded']" :key="layout" class="pick-layout" :class="layout"
          aria-hidden="true">
          <span v-if="layout === 'compact'" class="portrait"><Poster :src="film.image" /></span>
          <span class="names">
            <strong :title="title(film)">{{ title(film) }}</strong>
            <em v-if="subtitle(film)">{{ subtitle(film) }}</em>
            <small v-if="layout === 'expanded'">
              {{ facts(film) }}
              <span v-if="isVisibleRating(film.rating)"> · {{ ratingLabel(film.rating) }} {{ film.rating.display }}</span>
            </small>
          </span>
          <ArrowUpRight v-if="layout === 'expanded'" />
          <template v-else>
            <small class="genre">{{ film.genres?.slice(0, 2).join(' / ') }}</small>
            <small class="runtime">{{ film.runtime_minutes ? film.runtime_minutes + ' 分钟' : '' }}</small>
            <small class="year">{{ film.year }}</small>
            <ChevronRight />
          </template>
        </span>
      </button>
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
.controls, .pick { color: var(--quiet) }
.controls :is(button, a) { width: 44px; height: 44px }
.controls [aria-pressed=true] svg { fill: var(--signal); color: var(--signal) }
.controls :disabled { opacity: .3; cursor: default }
.controls :is(a, button:enabled):hover { color: var(--signal) }
.pick {
  --expanded: 112px;
  --duration: 220ms;
  --fade-out: calc(var(--duration) * .4);
  position: relative;
  isolation: isolate;
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
  overflow: hidden;
  width: 100%;
  height: 74px;
  border-top: 1px solid var(--line);
  text-align: left;
  gap: 16px;
  padding-inline: 8px 16px;
  transition: height var(--duration) var(--ease);
}
.pick:active { transform: none }
.pick:focus-visible { outline-offset: -2px }
.pick-layout {
  grid-area: 1 / 2;
  display: flex;
  min-width: 0;
  align-items: center;
  gap: inherit;
  transition: opacity calc(var(--duration) - var(--fade-out)) ease-out var(--fade-out);
}
.pick[aria-expanded=true] .compact, .pick[aria-expanded=false] .expanded {
  opacity: 0;
  pointer-events: none;
  transition: opacity var(--fade-out) ease-in;
}
.portrait {
  position: relative;
  width: 34px;
  height: 49px;
  flex: none;
  display: grid;
  place-items: center;
}
.portrait > :is(img, .placeholder) {
  width: 100%;
  height: 100%;
  position: absolute;
  border-radius: 4px;
  transform: rotate(-4deg);
}
.still, .still img { transition: opacity var(--duration) ease-out }
.rank { font-size: 22px; text-align: center }
.names { display: grid; grid-template-columns: minmax(0, 1fr); flex: 1; min-width: 0; gap: 2px; line-height: 1.2 }
.names strong {
  display: -webkit-box;
  overflow: hidden;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow-wrap: anywhere;
  color: var(--ink);
  font-size: 16px;
}
.names em, .names small, .genre { overflow: hidden; white-space: nowrap; text-overflow: ellipsis }
.names em { font-size: 15px }
.genre { width: 18%; text-align: left }
.runtime { width: 11% }
.year { width: 48px; text-align: right }
.pick[aria-expanded=true] { height: var(--expanded) }
.expanded .names { flex: none; width: 52%; gap: 4px }
.expanded > svg { margin-left: auto; color: white; filter: drop-shadow(0 1px 2px #000a) }
.pick[aria-expanded=true] .rank, .pick[aria-expanded=false]:hover strong { color: var(--signal) }
.still {
  position: absolute;
  inset: 0 0 0 auto;
  width: 54%;
  z-index: -1;
  opacity: 0;
  overflow: hidden;
  background: linear-gradient(90deg, var(--wash), var(--quiet));
  mask-image: linear-gradient(90deg, transparent, #0002 40%, #000 70%);
}
.still::after { content: ''; position: absolute; inset: 0; background: linear-gradient(90deg, transparent 82%, #0007) }
.still img {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 100%;
  height: var(--expanded);
  object-position: 50% 40%;
  opacity: 0;
}
.still img.ready, .pick[aria-expanded=true] .still { opacity: 1 }
@container (max-width: 680px) {
  .pick { --expanded: 94px; height: 66px; grid-template-columns: 23px minmax(0, 1fr); gap: 10px; padding-inline: 0 8px }
  .portrait { width: 31px; height: 44px }
  .rank { font-size: 19px }
  .genre, .runtime, .names small span { display: none }
  .names em { font-size: 14px }
  .year { width: auto }
  .expanded .names { width: calc(65cqw - 33px); gap: 3px }
  .still { width: 63% }
  h2 { font-size: 23px }
}
@container (max-width: 330px) {
  .lineup-head { padding-bottom: 6px }
  h1 { font-size: 24px }
  .names small { font-size: 12px }
  .expanded .names { width: calc(70cqw - 33px) }
  .still { width: 54% }
}
@media (prefers-reduced-motion: reduce) {
  .pick { --duration: 0ms }
}
</style>
