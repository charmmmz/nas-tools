<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { ArrowUpRight, Check, ChevronLeft, ChevronRight, Heart, Play, X } from '@lucide/vue'
import { playLink, serverName, subtitle, title, type Film, type Section } from './api'
import type { lineupPage } from './discoverModel'
import { ratingLabel } from './providerMarks'
import Art from './Art.vue'
import Poster from './Poster.vue'

const props = defineProps<{
  section: Section
  page: ReturnType<typeof lineupPage>
  preview?: boolean
  saved: boolean
  busy: boolean
}>()
const emit = defineEmits<{ select: [film: Film]; details: []; save: [] }>()
const root = ref<HTMLElement>()
const all = ref<HTMLDialogElement>()
const number = (n: number) => String(n + 1).padStart(2, '0')
function facts(film: Film) {
  return [film.year, film.genres?.[0], film.runtime_minutes ? film.runtime_minutes + ' 分钟' : '']
    .filter(Boolean).join(' · ')
}

function select(film?: Film, focus = false) {
  if (!film) return
  all.value?.close()
  emit('select', film)
  if (focus) nextTick(() => root.value?.querySelector<HTMLButtonElement>('[aria-expanded="true"]')?.focus())
}

function keys(e: KeyboardEvent) {
  if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
  if (e.isComposing || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey ||
      document.querySelector('dialog[open]') || !root.value || root.value.getBoundingClientRect().bottom < 120) return
  if (e.target !== document.body && !root.value.contains(e.target as Node)) return
  e.preventDefault()
  const items = props.section.items
  const step = e.key === 'ArrowLeft' ? -1 : 1
  select(items[(props.page.index + step + items.length) % items.length], e.target !== document.body)
}
onMounted(() => { if (!props.preview) document.addEventListener('keydown', keys) })
onUnmounted(() => document.removeEventListener('keydown', keys))

let touch: Touch | undefined
function swipe(e: TouchEvent) {
  const start = touch
  touch = undefined
  if (!start || !e.changedTouches.length) return
  const dx = e.changedTouches[0].clientX - start.clientX
  const dy = e.changedTouches[0].clientY - start.clientY
  if (Math.abs(dx) > 44 && Math.abs(dx) > Math.abs(dy) * 1.5)
    select(dx < 0 ? props.page.next : props.page.previous)
}
</script>

<template>
  <section ref="root" class="picks" :aria-label="section.title">
    <div class="lineup-head">
      <h2>
        <button aria-haspopup="dialog" :aria-label="section.title + '，查看全部 ' + section.items.length + ' 部电影'"
          @click="all?.showModal()">
          <small>电影 <i></i> 共 {{ section.items.length }} 部</small>
          <span>{{ section.title }} <ChevronRight /></span>
        </button>
      </h2>
      <div class="controls">
        <button :aria-label="saved ? '取消收藏' : '收藏'" :title="saved ? '取消收藏' : '收藏'"
          :aria-pressed="saved" :disabled="busy" @click="emit('save')"><Heart /></button>
        <a v-if="playLink(page.current)" :href="playLink(page.current)" target="_blank" rel="noopener noreferrer"
           :aria-label="'打开 ' + serverName(page.current)" :title="'打开 ' + serverName(page.current)"><Play /></a>
        <div v-if="page.next || page.previous" class="pages" role="group" aria-label="片单翻页">
          <button aria-label="上一页" :disabled="!page.previous" @click="select(page.previous)"><ChevronLeft /></button>
          <span aria-live="polite">{{ page.start + 1 }}–{{ page.start + page.visible.length }}</span>
          <button aria-label="下一页" :disabled="!page.next" @click="select(page.next)"><ChevronRight /></button>
        </div>
      </div>
    </div>
    <div class="rows" @touchstart.passive="touch = $event.touches.length === 1 ? $event.touches[0] : undefined"
      @touchend.passive="swipe" @touchcancel="touch = undefined">
      <button v-for="(film, i) in page.visible" :key="film.key" class="pick"
        :aria-expanded="film.key === page.current.key"
        :aria-label="[number(page.start + i), title(film), facts(film), film.key === page.current.key ? '查看详情' : '展开影片'].join('，')"
        @click="film.key === page.current.key ? emit('details') : select(film)">
        <span class="still"><Art :item="film" /></span>
        <em class="rank">{{ number(page.start + i) }}</em>
        <Poster :src="film.image" />
        <span class="names">
          <strong :title="title(film)">{{ title(film) }}</strong>
          <em v-if="subtitle(film)">{{ subtitle(film) }}</em>
          <small v-if="film.key === page.current.key">
            {{ facts(film) }}
            <span v-if="film.rating?.display"> · {{ ratingLabel(film.rating) }} {{ film.rating.display }}</span>
          </small>
        </span>
        <template v-if="film.key === page.current.key"><ArrowUpRight /></template>
        <template v-else>
          <small class="genre">{{ film.genres?.slice(0, 2).join(' / ') }}</small>
          <small class="runtime">{{ film.runtime_minutes ? film.runtime_minutes + ' 分钟' : '' }}</small>
          <small class="year">{{ film.year }}</small>
          <ChevronRight />
        </template>
      </button>
    </div>
    <dialog ref="all" :aria-label="section.title + '完整片单'" @click.self="all?.close()">
      <div class="sheet">
        <div class="lineup-head">
          <h2>{{ section.title }}</h2>
          <button aria-label="关闭" @click="all?.close()"><X /></button>
        </div>
        <button v-for="(film, i) in section.items" :key="film.key" class="pick"
          :aria-current="film.key === page.current.key" @click="select(film, true)">
          <em class="rank">{{ number(i) }}</em>
          <Poster :src="film.image" />
          <span class="names"><strong>{{ title(film) }}</strong><small>{{ facts(film) }}</small></span>
          <Check v-if="film.key === page.current.key" /><ChevronRight v-else />
        </button>
      </div>
    </dialog>
  </section>
</template>

<style scoped>
.picks {
  container-type: inline-size;
  font-variant-numeric: tabular-nums;
}
.lineup-head, .controls, .pages, h2 span, h2 small {
  display: flex;
  align-items: center;
}
.lineup-head {
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px;
  padding-bottom: 14px;
}
h2 button { flex-direction: column; align-items: flex-start; font-weight: inherit; gap: 4px }
h2 span { gap: 5px }
h2 small { color: var(--signal); font: 600 12px/1.4 system-ui; letter-spacing: 1px; gap: 9px }
h2 i { width: 24px; height: 1px; background: currentColor }
.controls, .pick { color: var(--quiet) }
.controls :is(button, a), .sheet .lineup-head button { width: 44px; height: 44px }
.controls [aria-pressed=true] svg { fill: var(--signal); color: var(--signal) }
.controls :disabled { opacity: .3; cursor: default }
.controls :is(a, button:enabled):hover { color: var(--signal) }
.pages { margin-left: 12px; font-size: 14px }
.pages span { min-width: 36px; text-align: center }
.rows { touch-action: pan-y pinch-zoom }
.pick {
  position: relative;
  isolation: isolate;
  display: flex;
  width: 100%;
  height: 74px;
  border-top: 1px solid var(--line);
  text-align: left;
  gap: 16px;
  padding-inline: 8px 16px;
  transition: height .21s var(--ease);
}
.pick:active { transform: none }
.pick:focus-visible { outline-offset: -2px }
.pick > :is(img, .placeholder) {
  width: 34px;
  height: 49px;
  flex: none;
  border-radius: 4px;
  transform: rotate(-4deg);
}
.rank { font-size: 22px; text-align: center; width: 28px; flex: none }
.names { display: grid; flex: 1; min-width: 0; gap: 2px; line-height: 1.2 }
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
.pick[aria-expanded=true] { height: 112px }
.pick[aria-expanded=true] > :is(img, .placeholder) { display: none }
.pick[aria-expanded=true] .names { flex: none; width: 48%; gap: 4px }
.pick[aria-expanded=true] .names strong { font-size: 21px }
.pick[aria-expanded=true] > svg { margin-left: auto; color: white; filter: drop-shadow(0 1px 2px #000a) }
.pick:is([aria-expanded=true], [aria-current=true]) :is(.rank, strong), .pick:hover strong { color: var(--signal) }
.still {
  position: absolute;
  inset: 0 0 0 auto;
  width: 58%;
  z-index: -1;
  opacity: 0;
  overflow: hidden;
  mask-image: linear-gradient(90deg, transparent, #0002 30%, #000 65%);
  transition: opacity .21s ease-out;
}
.still::after { content: ''; position: absolute; inset: 0; background: linear-gradient(90deg, transparent 82%, #0007) }
.still :deep(.scene) { top: 50%; transform: translateY(-50%); height: 112px }
.pick[aria-expanded=true] .still { opacity: 1 }
.sheet { padding: 14px 20px 10px }
.sheet .lineup-head { position: sticky; top: 0; z-index: 1; background: var(--panel); padding-bottom: 6px }
.sheet .pick { height: 68px; padding-inline: 0; gap: 10px }
@container (max-width: 680px) {
  .pick { height: 66px; gap: 10px; padding-inline: 0 8px }
  .pick > :is(img, .placeholder) { width: 31px; height: 44px }
  .rank { width: 23px; font-size: 19px }
  .genre, .runtime, .names small span { display: none }
  .names em { font-size: 14px }
  .year { width: auto }
  .pick[aria-expanded=true] { height: 94px }
  .pick[aria-expanded=true] .names { width: 48%; gap: 3px }
  .pick[aria-expanded=true] .names strong { font-size: 17px }
  .still { width: 65%; mask-image: linear-gradient(90deg, transparent, #0002 35%, #000 67%) }
  .still :deep(.scene) { height: 94px }
  .pages { margin-left: 0 }
  h2 { font-size: 23px }
}
@container (max-width: 330px) {
  .lineup-head { padding-bottom: 6px }
  .controls { width: 100% }
  .pages { margin-left: auto }
  .pick[aria-expanded=true] .names { width: 50% }
  .names small { font-size: 12px }
}
@media (prefers-reduced-motion: reduce) {
  .pick, .still, .still :deep(.shot) { transition: none }
}
</style>
