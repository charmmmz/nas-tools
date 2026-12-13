<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { ArrowLeft, ArrowRight, ArrowUpRight, ChevronRight, Play } from '@lucide/vue'
import {
  badge,
  facts,
  playLink,
  progress,
  request,
  serverName,
  subtitle,
  title,
  type Film,
  type Discovery,
} from './api'
import Poster from './Poster.vue'
import Art from './Art.vue'
import Notice from './Notice.vue'

const emit = defineEmits<{ details: [film: Film, section: string]; select: [film?: Film] }>()
const { data, isPending, error, refetch, isFetching } = useQuery({
  queryKey: ['discover'],
  queryFn: ({ signal }) => request<Discovery>('discover', signal),
})
const sections = computed(() => (data.value?.sections ?? []).filter((s) => s.items.length > 0))
const main = computed(() => {
  for (const key of ['top_picks', 'recent', 'high_rated', 'because_watched', 'continue', 'trending']) {
    const section = sections.value.find((s) => s.id === key)
    if (section) return section
  }
  return sections.value[0]
})
const shelfOrder = ['continue', 'recent']
const shelves = computed(() =>
  sections.value
    .filter((s) => s !== main.value)
    .sort((a, b) => {
      const priority = (key: string) => (shelfOrder.includes(key) ? shelfOrder.indexOf(key) : 2)
      return priority(a.id) - priority(b.id)
    }),
)
const pick = ref(0)
const count = computed(() => main.value?.items.length || 0)
const current = computed(() => main.value?.items[pick.value])
const first = computed(() => Math.floor(pick.value / 5) * 5)
const lineup = computed(() => main.value?.items.slice(first.value, first.value + 5) ?? [])
const focusContainer = ref<HTMLElement>()
const hero = ref<HTMLElement>()
const compact = matchMedia('(max-width:800px)')
watch(count, (n) => {
  if (pick.value >= n) pick.value = Math.max(0, n - 1)
})
watch(current, (item) => emit('select', item), { immediate: true })
function choose(index: number, fromList = false) {
  if (!count.value) return
  pick.value = (index + count.value) % count.value
  if (fromList && compact.matches && hero.value && hero.value.getBoundingClientRect().bottom < 220) {
    hero.value.scrollIntoView({
      block: 'center',
      behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'instant' : 'smooth',
    })
  }
}
function keys(e: KeyboardEvent) {
  if (
    !count.value ||
    e.isComposing ||
    e.defaultPrevented ||
    e.metaKey ||
    e.ctrlKey ||
    e.altKey ||
    document.querySelector('dialog[open]')
  )
    return
  const inList = focusContainer.value?.contains(e.target as Node)
  if (!inList && (hero.value?.getBoundingClientRect().bottom ?? 0) < 120) return
  if (!inList && !hero.value?.contains(e.target as Node) && e.target !== document.body) return
  if (!inList && ['ArrowUp', 'ArrowDown'].includes(e.key)) return
  const step = ['ArrowRight', 'ArrowDown'].includes(e.key)
    ? 1
    : ['ArrowLeft', 'ArrowUp'].includes(e.key)
      ? -1
      : 0
  if (!step) return
  e.preventDefault()
  choose(pick.value + step)
  if (inList) nextTick(() => focusContainer.value?.querySelector<HTMLButtonElement>('.active')?.focus())
}
let touch: Touch | undefined
function begin(e: TouchEvent) {
  touch = e.touches.length === 1 && !(e.target as Element).closest('button,a') ? e.touches[0] : undefined
}
function swipe(e: TouchEvent) {
  const start = touch
  touch = undefined
  if (!start) return
  const dx = e.changedTouches[0].clientX - start.clientX
  const dy = e.changedTouches[0].clientY - start.clientY
  if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.5) choose(pick.value + (dx < 0 ? 1 : -1))
}
function scrollShelf(e: MouseEvent, direction: number) {
  const shelf = (e.currentTarget as HTMLElement).closest('section')?.querySelector('.rail')
  shelf?.scrollBy({
    left: direction * shelf.clientWidth * 0.9,
    behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
  })
}
onMounted(() => document.addEventListener('keydown', keys))
onUnmounted(() => document.removeEventListener('keydown', keys))
</script>
<template>
  <div>
    <Notice
      v-if="!current"
      :busy="isPending || isFetching"
      :error="error"
      empty="还没有可推荐的影片，请检查媒体库同步状态。"
      @retry="refetch()"
    />
    <template v-else>
      <section class="spread" aria-label="为你推荐">
        <article
          ref="hero"
          class="hero"
          @touchstart.passive="begin"
          @touchend.passive="swipe"
          @touchcancel="touch = undefined"
        >
          <Transition name="dissolve"><Art :key="current.key" :item="current" /></Transition>
          <div class="shade"></div>
          <div class="words">
            <Transition name="label" mode="out-in">
              <div :key="current.key" aria-live="polite">
                <div class="film-title">
                  <h1 :class="{ long: title(current).length > 7 }" :title="title(current)">
                    {{ title(current) }}
                  </h1>
                  <em v-if="subtitle(current)">{{ subtitle(current) }}</em>
                </div>
                <div class="facts">
                  <span v-for="fact in facts(current)" :key="fact">{{ fact }}</span>
                  <span v-if="current.rating?.display"
                    >{{ current.rating.label }} {{ current.rating.display }}</span
                  >
                </div>
              </div>
            </Transition>
            <div class="hero-actions">
              <button class="primary" @click="emit('details', current, main.id)">
                影片详情 <ArrowUpRight />
              </button>
              <a
                v-if="playLink(current)"
                class="alternate"
                :href="playLink(current)"
                target="_blank"
                rel="noopener noreferrer"
              >
                <Play />{{ current.progress_percent ? '继续观看' : '打开 ' + serverName(current) }}
              </a>
            </div>
          </div>
          <div class="pacing" v-if="count > 1">
            <button class="round" aria-label="上一部" @click="choose(pick - 1)"><ArrowLeft /></button>
            <button class="round" aria-label="下一部" @click="choose(pick + 1)"><ArrowRight /></button>
          </div>
        </article>
        <aside class="index">
          <div class="edition">
            <div>
              <div class="kicker">
                {{ main.id === 'top_picks' ? '馆内精选' : main.title }} <span></span> {{ pick + 1 }} /
                {{ count }}
              </div>
              <h2>为你推荐</h2>
            </div>
            <svg
              class="orbit"
              viewBox="0 0 110 82"
              aria-hidden="true"
              :style="{ transform: 'rotate(' + pick * 9 + 'deg)' }"
            >
              <g fill="none" stroke="currentColor" stroke-width="1.1">
                <circle cx="55" cy="42" r="29" />
                <ellipse cx="55" cy="42" rx="53" ry="12" transform="rotate(-34 55 42)" />
                <ellipse cx="55" cy="42" rx="46" ry="18" transform="rotate(-34 55 42)" />
                <circle cx="55" cy="42" r="11" />
              </g>
              <circle cx="55" cy="42" r="5" fill="currentColor" />
              <circle cx="89" cy="11" r="3.6" fill="currentColor" />
            </svg>
          </div>
          <div ref="focusContainer" class="lineup">
            <button
              v-for="(film, i) in lineup"
              :key="film.key"
              class="entry"
              :class="{ active: film.key === current.key }"
              :aria-pressed="film.key === current.key"
              @click="film.key === current.key ? emit('details', film, main.id) : choose(first + i, true)"
            >
              <i class="number">{{ String(first + i + 1).padStart(2, '0') }}</i>
              <Poster :src="film.image" />
              <span class="entry-name"
                ><strong :title="title(film)">{{ title(film) }}</strong
                ><em>{{ subtitle(film) || film.reason || film.year }}</em></span
              >
              <span class="state">{{ film.progress_percent ? badge(film) : film.year || badge(film) }}</span>
              <span v-if="film.key === current.key" class="pointer"><ArrowLeft /></span
              ><ChevronRight v-else class="faint" />
            </button>
          </div>
        </aside>
      </section>
      <section class="recents" v-for="section in shelves" :key="section.id">
        <div class="block-title">
          <h2>{{ section.id === 'recent' ? '最近入库' : section.title }}</h2>
          <span class="shelf-tools" v-if="section.items.length > 2">
            <button class="small" aria-label="向前浏览" @click="scrollShelf($event, -1)">
              <ArrowLeft />
            </button>
            <button class="small" aria-label="向后浏览" @click="scrollShelf($event, 1)">
              <ArrowRight />
            </button>
          </span>
        </div>
        <div class="rail" :class="{ resume: section.id === 'continue' }">
          <button
            class="tile"
            v-for="film in section.items"
            :key="film.key"
            @click="emit('details', film, section.id)"
          >
            <span class="cover"
              ><Poster :src="film.image" />
              <span v-if="film.progress_percent" class="progress"
                ><i :style="{ width: progress(film.progress_percent) + '%' }"></i
              ></span>
            </span>
            <span
              ><strong>{{ title(film) }}</strong
              ><small>{{ [film.year, badge(film)].filter(Boolean).join(' · ') }}</small></span
            >
          </button>
        </div>
      </section>
    </template>
  </div>
</template>
