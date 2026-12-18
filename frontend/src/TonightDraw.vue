<script setup lang="ts">
import FramedStill from './FramedStill.vue'
import LoadingStatus from './LoadingStatus.vue'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { ArrowUpRight, ChevronsUpDown, Clock, Film as FilmIcon, RefreshCw, RotateCcw, Theater, X } from '@lucide/vue'
import { playLink, request, serverName, subtitle, title, type Discovery, type Film } from './api'
import { appearance } from './appearance'
import { drawThree, genres, lengths, moods, tonightDeck, type DrawPreferences } from './tonight'
import { previewBackdrop } from './artwork'
import ProviderMark from './ProviderMark.vue'
import { isVisibleRating } from './providerMarks'

const emit = defineEmits<{ close: []; details: [film: Film] }>()
const { data, isFetching, error, refetch } = useQuery({
  queryKey: ['discover'],
  queryFn: ({ signal }) => request<Discovery>('discover', signal),
})
const deck = computed(() => tonightDeck(data.value?.sections ?? []))
const preferences = reactive<DrawPreferences>({ duration: '不限', genre: '不限', mood: '不限' })
const filters = [
  { key: 'genre', label: '类型', icon: FilmIcon, options: Object.keys(genres) },
  { key: 'duration', label: '片长', icon: Clock, options: lengths },
  { key: 'mood', label: '氛围', icon: Theater, options: Object.keys(moods) },
] as const
const panel = ref<HTMLDialogElement>()
const heading = ref<HTMLElement>()
const hand = shallowRef<Film[]>([])
const round = ref(0)
const canShuffle = ref(false)
const selection = ref<number>()
const pick = computed(() => selection.value == null ? undefined : hand.value[selection.value])
const theme = computed(() => appearance.dark ? 'dark' : 'light')
const today = new Date()
const date = today.toLocaleDateString('zh-CN', { month: 'long', day: 'numeric' })
const weekday = today.toLocaleDateString('zh-CN', { weekday: 'long' })
const facts = computed(() => {
  const film = pick.value
  if (!film) return ''
  return [
    film.year,
    film.runtime_minutes && film.runtime_minutes + ' 分钟',
    film.genres?.slice(0, 2).join(' / '),
    isVisibleRating(film.rating) && film.rating.display,
  ].filter(Boolean).join(' · ')
})

function deal(previous: Film[] = []) {
  const { cards, canShuffle: more } = drawThree(deck.value, preferences, previous)
  // Preferences choose the three films. Seat numbers carry no ranking information.
  for (let i = cards.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[cards[i], cards[j]] = [cards[j], cards[i]]
  }
  hand.value = cards
  canShuffle.value = more
  round.value++
}

watch([deck, preferences], () => {
  if (!pick.value) deal()
}, { immediate: true })

function select(index?: number) {
  if (index == null && pick.value) deal([pick.value])
  selection.value = index
  nextTick(() => {
    panel.value?.scrollTo(0, 0)
    heading.value?.focus({ preventScroll: true })
  })
}

onMounted(() => panel.value?.showModal())
onBeforeUnmount(() => panel.value?.close())
</script>

<template>
  <dialog
    ref="panel"
    class="screening"
    aria-label="今晚放映"
    @cancel.prevent="emit('close')"
    @keydown.stop
    @click.self="emit('close')"
  >
    <div class="program">
      <header>
        <img :src="'/static/img/row9/wordmark-' + theme + '.webp'" alt="Row 9" />
        <button v-if="!pick && canShuffle" aria-label="换一组" title="换一组" @click="deal(hand)">
          <RefreshCw />
        </button>
        <button aria-label="关闭" title="关闭" @click="emit('close')"><X /></button>
      </header>
      <div v-if="pick" class="result">
        <div class="ticket" aria-hidden="true">
          <div class="still">
            <img :src="'/static/img/row9/horizon-' + theme + '.webp'" alt="" />
            <FramedStill v-if="previewBackdrop(pick)" :src="previewBackdrop(pick)" mode="ticket" />
          </div>
          <div class="stub">ROW 9 <i>0{{ (selection ?? 0) + 1 }}</i></div>
        </div>
        <div class="info">
          <h2 ref="heading" tabindex="-1">{{ title(pick) }}</h2>
          <p v-if="subtitle(pick)" class="original">{{ subtitle(pick) }}</p>
          <p v-if="facts" class="facts-line">{{ facts }}</p>
          <p v-if="pick.overview" class="synopsis">{{ pick.overview }}</p>
          <progress v-if="pick.progress_percent" aria-label="观看进度" :value="pick.progress_percent" max="100" />
          <a v-if="playLink(pick)" class="primary" :href="playLink(pick)" target="_blank" rel="noopener noreferrer">
            <ProviderMark :name="serverName(pick)" />打开 {{ serverName(pick) }} <ArrowUpRight />
          </a>
          <div class="actions">
            <button @click="select()"><RotateCcw />再选一张</button>
            <button @click="emit('details', pick)">影片详情</button>
          </div>
        </div>
      </div>
      <div v-else-if="deck.length < 3" class="empty">
        <LoadingStatus v-if="isFetching" label="正在加载影片" />
        <template v-else>
          <p role="status">{{ error ? '暂时无法加载影片' : '推荐影片不足三部' }}</p>
          <button @click="refetch()">重试</button>
        </template>
      </div>
      <div v-else class="selection">
        <div class="heading">
          <p>{{ date }}<span></span>{{ weekday }}</p>
          <h2 ref="heading" tabindex="-1" autofocus>今晚放映</h2>
        </div>
        <div class="seats">
          <div class="hand" :key="round">
            <button
              v-for="n in 3" :key="n"
              class="ticket"
              :aria-label="'第 9 排，' + n + ' 座，查看电影'"
              :disabled="!hand.length"
              @click="select(n - 1)"
            >
              <span class="print">
                <img :src="'/static/img/row9/horizon-' + theme + '.webp'" alt="" :style="{ left: (1 - n) * 100 + '%' }" />
              </span>
              <span class="stub">ROW 9 <i>0{{ n }}</i></span>
            </button>
          </div>
          <div v-if="!hand.length" class="shortage" role="status">
            该类型的影片不足三部
            <button @click="preferences.genre = '不限'">查看全部类型</button>
          </div>
          <span v-else class="sr-only" role="status">第 {{ round }} 组，选一张票查看电影</span>
        </div>
        <div class="preferences">
          <label v-for="filter in filters" :key="filter.key">
            <component :is="filter.icon" />
            {{ filter.label }}
            <span aria-hidden="true">{{ preferences[filter.key] }}</span>
            <ChevronsUpDown />
            <select v-model="preferences[filter.key]" :aria-label="filter.label">
              <option v-for="option in filter.options" :key="option" :value="option">{{ option }}</option>
            </select>
          </label>
        </div>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
.screening {
  width: min(914px, calc(100% - 36px));
  max-height: 94dvh;
  overflow: auto;
  overscroll-behavior: contain;
  background: var(--paper);
}
.program {
  padding: 20px 32px 40px;
  font-size: 15px;
}
header,
.heading p,
.preferences label,
.stub,
.actions,
.shortage {
  display: flex;
  align-items: center;
}
header {
  margin-bottom: 24px;
}
header img {
  height: 30px;
  margin-right: auto;
}
button {
  min-height: 44px;
}
header button {
  width: 44px;
  border-radius: 50%;
}
header button:last-child {
  margin-right: -10px;
}
svg {
  width: 18px;
  height: 18px;
  stroke-width: 1.75;
}
header svg {
  width: 21px;
  height: 21px;
}
.selection {
  display: grid;
  grid-template-columns: minmax(240px, 31%) 1fr;
  grid-template-areas: 'title seats' 'preferences seats';
  grid-template-rows: auto auto;
  gap: 28px 48px;
  align-items: center;
}
.heading {
  grid-area: title;
  align-self: end;
}
.heading p {
  gap: 10px;
  font-weight: 600;
  color: var(--signal);
  font-size: 12px;
  letter-spacing: 0.09em;
  margin-bottom: 7px;
}
.heading p span {
  width: 25px;
  height: 1px;
  background: currentColor;
}
h2 {
  font: 650 clamp(29px, 3vw, 36px)/1.22 var(--serif);
  outline: none;
  overflow-wrap: anywhere;
}
.preferences {
  grid-area: preferences;
  align-self: start;
  border-top: 1px solid var(--line);
}
.preferences label {
  position: relative;
  gap: 12px;
  border-bottom: 1px solid var(--line);
  min-height: 56px;
}
.preferences label span {
  margin-left: auto;
}
.preferences svg,
.preferences label span,
.facts-line,
.shortage {
  color: var(--quiet);
}
.preferences svg:last-of-type {
  width: 15px;
}
select {
  position: absolute;
  inset: 0;
  cursor: pointer;
  width: 100%;
  height: 100%;
  opacity: 0;
  font-size: 16px;
}
.preferences label:focus-within {
  outline: 2px solid var(--signal);
  outline-offset: 2px;
}
.seats {
  grid-area: seats;
  min-width: 0;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  clip-path: inset(50%);
  overflow: hidden;
}
.hand {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: clamp(8px, 1.3vw, 12px);
}
.ticket {
  display: block;
  overflow: hidden;
  border-radius: 7px;
}
.hand .ticket {
  touch-action: manipulation;
}
.ticket:disabled {
  opacity: 0.48;
  cursor: default;
}
.print {
  display: block;
  position: relative;
  aspect-ratio: 5/9;
  overflow: hidden;
}
.print img {
  position: absolute;
  top: 0;
  display: block;
  width: 300%;
  max-width: none;
  height: 100%;
}
.print::after {
  content: '';
  position: absolute;
  inset: 0;
  border: 1px solid color-mix(in srgb, var(--ink) 10%, transparent);
}
.stub {
  position: relative;
  justify-content: space-between;
  height: 55px;
  padding: 5px 12px 0;
  font: 600 10px/1 var(--mono);
  letter-spacing: 0.05em;
  color: #26241f;
  background: radial-gradient(circle at 0 6px, var(--paper) 5.5px, transparent 6px),
    radial-gradient(circle at 100% 6px, var(--paper) 5.5px, transparent 6px), #f0ebdb;
}
.stub::before {
  content: '';
  position: absolute;
  inset: 6px 8px auto;
  border-top: 1px dashed #0004;
}
.stub i {
  font: italic 29px/1 var(--latin);
}
.shortage,
.actions {
  justify-content: space-between;
  gap: 8px;
  margin-top: 8px;
  font-size: 14px;
}
.empty {
  min-height: 220px;
  display: grid;
  justify-items: center;
  align-content: center;
  gap: 12px;
}
.empty button,
.shortage button {
  color: var(--signal);
}
.result {
  display: grid;
  grid-template-columns: minmax(260px, 48%) 1fr;
  align-items: center;
  gap: 46px;
}
.still {
  position: relative;
  aspect-ratio: 2.6;
  overflow: hidden;
  background: var(--wash);
}
.still img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.info {
  min-width: 0;
  overflow-wrap: anywhere;
}
.info p {
  margin-top: 12px;
  line-height: 1.55;
}
.info .original {
  font: italic 20px/1.2 var(--latin);
}
.facts-line {
  font-size: 14px;
}
.synopsis {
  display: -webkit-box;
  -webkit-line-clamp: 5;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
progress {
  display: block;
  margin-top: 10px;
  width: 100%;
  height: 4px;
  accent-color: var(--signal);
}
.primary {
  --mark-ink: currentColor;
  width: 100%;
  min-height: 48px;
  margin-top: 20px;
  font-size: 16px;
}
@media (hover: hover) {
  header button:hover,
  .preferences label:hover {
    background: var(--wash);
  }
  .hand button:enabled:hover {
    transform: translateY(-4px);
  }
  .actions button:hover {
    color: var(--signal);
  }
}
@media (prefers-reduced-motion: no-preference) {
  .hand button:enabled,
  .result {
    animation: issue 240ms var(--ease) backwards;
  }
  .hand button:nth-child(2) { animation-delay: 40ms; }
  .hand button:nth-child(3) { animation-delay: 80ms; }
}
@keyframes issue {
  from { opacity: 0; transform: translateY(7px); }
}
@media (max-width: 780px), (orientation: portrait) {
  .screening {
    width: min(560px, calc(100% - 20px));
  }
  .program { padding: 14px 20px 26px; }
  .selection {
    grid-template-areas: 'title' 'seats' 'preferences';
    grid-template-columns: 1fr;
    gap: 24px;
  }
  .result {
    grid-template-columns: 1fr;
    gap: 22px;
  }
  .result .ticket {
    width: min(100%, 430px);
    justify-self: center;
  }
}
@media (max-width: 370px) {
  .program { padding-inline: 14px; }
  .hand .stub { padding-inline: 8px; font-size: 9px; }
  .hand .stub i { font-size: 25px; }
}
</style>
