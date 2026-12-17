<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import { lookup } from './filmLookup'
import { computed, ref, watch, onUnmounted, nextTick } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { useInfiniteQuery, useQuery } from '@tanstack/vue-query'
import {
  BookmarkCheck,
  ChevronDown,
  ChevronRight,
  CircleCheck,
  CircleX,
  Clapperboard,
  Search,
  TvMinimal,
} from '@lucide/vue'
import { allowed, facts, request, session, subtitle, type Download, type Film } from './api'
import { collection, target, taskLabel, type FilmPage, type SearchFilm, type Specs } from './filmStatus'
import { searchFormats } from './library'
import FilmListFormats from './FilmListFormats.vue'
import Art from './Art.vue'
import Poster from './Poster.vue'
import SearchDetails from './SearchDetails.vue'
import FilmDetail from './FilmDetail.vue'
import { useFilmFeed } from './filmDetail'
import DownloadRing from './DownloadRing.vue'
import Notice from './Notice.vue'

const emit = defineEmits<{ details: [film: Film];select:[film?:Film] }>()
const route = useRoute()
const router = useRouter()
const mobile = matchMedia('(max-width: 800px)')
const narrow = ref(mobile.matches)
const resize = () => (narrow.value = mobile.matches)
mobile.addEventListener('change', resize)
const input = ref<HTMLInputElement>()
const root = ref<HTMLElement>()
const query = computed(() =>
  String(route.query.q || '')
    .trim()
    .slice(0, 120),
)
const source = computed(() =>
  ['tmdb', 'douban'].includes(String(route.query.source)) ? String(route.query.source) : session.source,
)
const text = ref(query.value)
const kind = computed(() => (route.query.kind === 'MOV' || route.query.kind === 'TV' ? route.query.kind : ''))
const types = [
  { id: '', name: '全部' },
  { id: 'MOV', name: '电影', icon: Clapperboard },
  { id: 'TV', name: '剧集', icon: TvMinimal },
]
const statuses = [
  { name: '全部状态', id: '' },
  ...(allowed('我的媒体库')
    ? [
        { name: '已入库', id: 'owned' },
        { name: '未入库', id: 'missing' },
      ]
    : []),
  ...(allowed('订阅管理') ? [{ name: '已订阅', id: 'following' }] : []),
  ...(allowed('下载管理')
    ? [
        { name: '下载中', id: 'active' },
        { name: '已暂停', id: 'paused' },
      ]
    : []),
]
const filters = computed(() =>
  statuses.filter((s) => source.value !== 'douban' || ['', 'owned', 'missing'].includes(s.id)),
)
const status = computed(() => filters.value.find((s) => s.id === route.query.status) || statuses[0])
function update(change: LocationQueryRaw) {
  return router.replace({ query: { ...route.query, ...change } })
}
function filter(change: LocationQueryRaw) {
  update({ ...change, pick: undefined })
}
let debounce: number
watch(query, (q) => {
  clearTimeout(debounce)
  text.value = q
})
function clear() {
  text.value = ''
  search()
  input.value?.focus()
}
function search(provider = source.value) {
  clearTimeout(debounce)
  const q = text.value.trim()
  if (q === query.value && provider === source.value) return
  router.replace({ query: { source: provider, q: q || undefined } })
}
watch(text, (value) => {
  clearTimeout(debounce)
  if (value.trim() !== query.value) debounce = window.setTimeout(search, 320)
})
onUnmounted(() => {
  clearTimeout(debounce)
  mobile.removeEventListener('change', resize)
})

const { data, isFetching, isFetchingNextPage, error, fetchNextPage, hasNextPage, refetch } = useInfiniteQuery(
  {
    queryKey: ['films', source, query] as const,
    initialPageParam: 1,
    enabled: computed(() => !!query.value),
    queryFn: ({ queryKey: [, provider, word], pageParam, signal }) =>
      lookup<FilmPage>('online', { q: word, source: provider, page: String(pageParam) }, signal),
    getNextPageParam: (last, pages) => (last.more ? pages.length + 1 : undefined),
  },
)
const films = computed(() => {
  const all = data.value?.pages.flatMap((p) => p.items) || []
  return [...new Map(all.map((f) => [f.key, f])).values()]
})
const unavailable = computed(() => [...new Set(data.value?.pages.flatMap((p) => p.unavailable))])
const feed = useFilmFeed(() => source.value === 'tmdb' && films.value.length > 0)
const { tasks, submitted, controlError, control, waiting, failure } = feed
const summaryOnly = ref(false)
const jobs = computed(() => {
  const map = new Map<string, Download[]>()
  for (const task of tasks.values()) {
    if (!task.film_key) continue
    const list = map.get(task.film_key) || []
    list.push(task)
    map.set(task.film_key, list)
  }
  return map
})
function matches(task: Download) {
  return status.value.id === 'paused' ? task.state === 'Stoped' : task.state !== 'Stoped'
}
const filtered = computed(() =>
  films.value.filter((f) => {
    switch (status.value.id) {
      case 'owned':
        return f.local === true
      case 'missing':
        return f.local === false
      case 'following':
        return !!f.subscriptions?.length
      case 'active':
      case 'paused':
        return jobs.value.get(f.key)?.some(matches)
      default:
        return true
    }
  }),
)
const rows = computed(() => filtered.value.filter((f) => !kind.value || f.type === kind.value))
// The outgoing page is still visible when the router first attempts to restore scrolling.
const savedTop = window.history.state?.scroll?.top
if (savedTop > 0) {
  const restore = watch(
    [root, rows],
    ([el, items]) => {
      if (!el || !items.length) return
      window.scrollTo({ top: savedTop })
      restore()
    },
    { flush: 'post' },
  )
}
const selected = computed(
  () => rows.value.find((f) => f.key === route.query.pick) || (narrow.value ? undefined : rows.value[0]),
)
watch([selected,summaryOnly,narrow],([film])=>emit('select',film),{immediate:true})
const libraryId = computed(() => selected.value?.library_id)
const { data: specs } = useQuery({
  queryKey: ['film-version', libraryId] as const,
  enabled: computed(() => !!libraryId.value && (narrow.value || summaryOnly.value)),
  queryFn: ({ queryKey: [, id], signal }) => request<Specs>('films/version/' + id, signal),
})
const resolutions = ref<Record<number, string>>({})
watch(
  specs,
  (v) => {
    if (libraryId.value && v?.resolution) resolutions.value[libraryId.value] = v.resolution
  },
  { immediate: true },
)
const preview = computed(
  () =>
    selected.value && {
      film: selected.value,
      specs: specs.value,
      tasks: jobs.value.get(selected.value.key) || [],
      submitted,
      offline: !!failure.value,
    },
)
const results = computed(() =>
  rows.value.map((film) => {
    const tasks = jobs.value.get(film.key) || []
    const job = tasks.find(matches) || tasks[0]
    const resolution = film.library_id ? resolutions.value[film.library_id] : undefined
    const formats = searchFormats(film, resolution)
    const stock = film.type === 'MOV' && formats ? '' : collection(film, resolution)
    const type = film.type === 'TV' ? '剧集' : '电影'
    const subscribed = !!film.subscriptions?.length
    const owned = film.local ? ['已入库', stock, formats?.label].filter(Boolean).join(' ') : ''
    const label = [film.title, type, film.year, subscribed ? '已订阅' : '', owned, job && taskLabel(job)]
      .filter(Boolean)
      .join('，')
    return { film, type, job, owned, stock, formats, subscribed, label, active: selected.value?.key === film.key }
  }),
)
function closeDetail() {
  summaryOnly.value = true
  nextTick(() =>
    root.value?.querySelector<HTMLButtonElement>('.current .film-row')?.focus({ preventScroll: true }),
  )
}
async function pick(film: SearchFilm) {
  summaryOnly.value = false
  const expand = narrow.value && selected.value?.key !== film.key
  await update({ pick: narrow.value && !expand ? undefined : film.key })
  if (expand) {
    await nextTick()
    root.value?.querySelector('.current')?.scrollIntoView({ block: 'nearest' })
  }
}
function keys(e: KeyboardEvent) {
  if (e.isComposing || e.keyCode === 229 || e.defaultPrevented) return
  const el = e.target as HTMLElement
  if (el.closest('.detail-wide') || (el.closest('.film-detail') && !['ArrowUp', 'ArrowDown'].includes(e.key)))
    return
  if (el.tagName === 'SELECT') return
  const buttons = [...(root.value?.querySelectorAll<HTMLButtonElement>('.film-row') || [])]
  const index = buttons.indexOf(el as HTMLButtonElement)
  const chosen = buttons[rows.value.findIndex((f) => f.key === selected.value?.key)]
  if (e.key === 'Escape' && chosen && el !== input.value) {
    e.preventDefault()
    if (narrow.value) update({ pick: undefined })
    chosen.focus({ preventScroll: true })
  }
  if (e.key === 'Enter' && el === input.value && (text.value.trim() !== query.value || error.value)) {
    e.preventDefault()
    if (text.value.trim() !== query.value) search()
    else refetch()
    return
  }
  if (!buttons.length) return
  if (e.key === 'Enter' && (index >= 0 || el === input.value)) {
    e.preventDefault()
    const button = index >= 0 ? buttons[index] : chosen || buttons[0]
    if (narrow.value || button !== chosen || summaryOnly.value) button.click()
    if (!narrow.value)
      nextTick(() =>
        root.value
          ?.querySelector<HTMLElement>('aside :is(.fd-actions,.film-facts) :is(button:not(:disabled),a)')
          ?.focus(),
      )
  }
  if (['ArrowUp', 'ArrowDown'].includes(e.key)) {
    e.preventDefault()
    const from = index < 0 && el !== input.value ? buttons.indexOf(chosen) : index
    const i =
      from < 0
        ? e.key === 'ArrowDown'
          ? 0
          : buttons.length - 1
        : (from + (e.key === 'ArrowDown' ? 1 : -1) + buttons.length) % buttons.length
    if (!narrow.value) buttons[i].click()
    buttons[i].focus({ preventScroll: true })
    buttons[i].scrollIntoView({ block: 'nearest' })
  }
}
</script>

<template>
  <section class="film-search" aria-label="影视搜索" ref="root" @keydown="keys">
    <div class="titles">
      <div class="lookup">
        <Search />
        <input
          ref="input"
          v-model="text"
          type="text"
          maxlength="120"
          autocomplete="off"
          enterkeyhint="search"
          aria-label="搜索电影或剧集"
          placeholder="片名、年份"
        />
        <button
          type="button"
          class="source"
          aria-label="切换来源"
          @click="search(source === 'tmdb' ? 'douban' : 'tmdb')"
        >
          {{ source === 'douban' ? '豆瓣' : 'TMDB' }}
        </button>
        <button v-if="text" class="small" aria-label="清空搜索" @click="clear">
          <CircleX />
        </button>
      </div>
      <div class="film-bar">
        <div role="group" aria-label="媒体类型">
          <button
            v-for="t in types"
            :key="t.id"
            :aria-pressed="kind === t.id"
            @click="filter({ kind: t.id || undefined })"
          >
            <component v-if="t.icon" :is="t.icon" />{{ t.name }}
            <span>{{ filtered.filter((f) => !t.id || f.type === t.id).length }}</span>
          </button>
        </div>
        <label v-if="filters.length > 1" :class="{ accent: status.id }">
          {{ status.name }}<ChevronDown />
          <select
            aria-label="按状态筛选"
            :value="status.id"
            @change="filter({ status: ($event.target as HTMLSelectElement).value || undefined })"
          >
            <option v-for="s in filters" :key="s.id" :value="s.id">{{ s.name }}</option>
          </select>
        </label>
      </div>
      <p v-if="unavailable.length" class="warning" role="status">
        {{ unavailable.join('、') }}暂时不可用 <button @click="refetch()">重试</button>
      </p>
      <p v-if="failure && films.length && source === 'tmdb'" class="warning" role="status">
        下载进度暂时无法更新
      </p>
      <p v-if="controlError" class="warning" role="alert">{{ controlError }}</p>
      <div v-if="!query" class="nothing">输入片名，搜索电影或剧集</div>
      <Notice
        loading-label="正在搜索影片"
        v-else-if="error || (!films.length && isFetching)"
        :busy="isFetching"
        :error="error"
        @retry="refetch()"
      />
      <div v-else-if="!rows.length" class="nothing">
        <LoadingStatus
          v-if="waiting && ['active', 'paused'].includes(status.id) && films.length"
          label="正在读取下载队列"
        />
        <template v-else>
          <span role="status">{{ films.length ? '没有符合筛选条件的影片' : '没有找到匹配的影片' }}</span>
          <button
            class="accent"
            v-if="kind || status.id"
            @click="filter({ kind: undefined, status: undefined })"
          >
            清除筛选
          </button>
        </template>
      </div>
      <div class="film-list">
        <article
          v-for="{ film, type, job, owned, stock, formats, subscribed, label, active } of results"
          :key="film.key"
          :class="{ current: active }"
        >
          <button
            type="button"
            class="film-row"
            :class="{ 'has-formats': formats }"
            :aria-pressed="narrow ? undefined : active"
            :aria-expanded="narrow ? active : undefined"
            :aria-label="label"
            @click="pick(film)"
          >
            <Poster :src="film.image" class="poster" />
            <strong :title="film.title">{{ film.title }}</strong>
            <span class="meta">
              <span :title="type"><TvMinimal v-if="film.type === 'TV'" /><Clapperboard v-else /></span>
              {{ film.year }}
              <span v-if="formats && film.spec_episode">E{{ String(film.spec_episode).padStart(2, '0') }}</span>
              <span v-if="subscribed" class="accent" title="已订阅"><BookmarkCheck /></span>
            </span>
            <span v-if="owned" class="stock" :class="{ alone: !job }" :title="owned"
              ><CircleCheck />{{ stock }}</span
            >
            <span v-if="job" class="job" :title="taskLabel(job)"
              ><DownloadRing :task="job" />{{ target(job) }}</span
            >
            <FilmListFormats v-if="formats" :formats="formats" />
            <ChevronRight v-if="narrow" class="expand" />
          </button>
          <SearchDetails
            v-if="narrow && active && preview"
            v-bind="preview"
            @details="emit('details', $event)"
            @control="control"
          />
        </article>
      </div>
      <button class="more-results" v-if="hasNextPage" :disabled="isFetching" @click="fetchNextPage()">
        <LoadingStatus v-if="isFetchingNextPage" label="正在加载更多" />
        <template v-else>显示更多</template>
      </button>
      <div class="keys" v-if="!narrow && rows.length">
        <kbd>↑</kbd><kbd>↓</kbd> 选片 <kbd>↵</kbd> 进入操作区
      </div>
    </div>
    <aside v-if="!narrow && selected && preview" aria-label="选中影片的详细状态">
      <FilmDetail
        v-if="!summaryOnly"
        inline
        :key="selected.key"
        :film="selected"
        @target="emit('select',$event)"
        @close="closeDetail"
        @resolution="selected.library_id && (resolutions[selected.library_id] = $event)"
      />
      <template v-else>
        <button class="picture" @click="summaryOnly = false" :aria-label="selected.title + ' 影片详情'">
          <Art :item="selected" :key="selected.key" />
          <span class="caption">
            <em>{{ subtitle(selected) }}</em>
            <strong>{{ selected.title }}</strong>
            <span>{{ [selected.type === 'TV' ? '剧集' : '电影', ...facts(selected)].join('　·　') }}</span>
          </span>
        </button>
        <SearchDetails
          :key="selected.key"
          v-bind="preview"
          @details="summaryOnly = false"
          @control="control"
        />
      </template>
    </aside>
  </section>
</template>

<style scoped>
.film-search {
  --shelf: light-dark(#24704f, #94cfae);
  display: grid;
  grid-template-columns: minmax(0, 43fr) minmax(0, 57fr);
  gap: clamp(26px, 4.15vw, 59px);
  align-items: start;
  overflow-wrap: anywhere;
}
.titles {
  min-width: 0;
  container-type: inline-size;
}
.lookup,
.film-bar,
.film-bar > div,
.film-bar label,
.meta,
.meta span,
.stock,
.job,
.keys {
  display: flex;
  align-items: center;
}
.lookup {
  gap: 10px;
  padding-bottom: 9px;
  color: var(--quiet);
  border-bottom: 1px solid var(--line);
}
.lookup:focus-within {
  border-color: var(--red);
}
.lookup input {
  flex: 1;
  height: 44px;
  font-size: 23px;
  font-weight: 550;
  outline: none;
  color: var(--ink);
  caret-color: var(--red);
}
.lookup input::placeholder {
  font-size: 16px;
  font-weight: 400;
}
.lookup .source {
  font-size: 12px;
  min-width: 44px;
  height: 44px;
  font-weight: 550;
}
.lookup .small {
  margin-inline: -8px;
}
.film-bar {
  gap: 7px;
  flex-wrap: wrap;
  justify-content: space-between;
  font-size: 13px;
  min-height: 54px;
  color: var(--quiet);
}
.film-bar > div {
  gap: clamp(9px, 4cqw, 19px);
}
.film-bar button,
.film-bar label {
  min-height: 44px;
  white-space: nowrap;
  gap: 5px;
  position: relative;
}
.film-bar svg {
  width: 14px;
  height: 14px;
}
.film-bar button[aria-pressed='true'],
.film-bar button:hover,
.source:hover {
  color: var(--signal);
  font-weight: 600;
}
.film-bar button span {
  color: var(--quiet);
  font-size: 12px;
  font-weight: 400;
}
.film-bar select {
  opacity: 0;
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  font-size: 16px;
  cursor: pointer;
}
.film-bar label:focus-within {
  outline: 2px solid var(--signal);
  outline-offset: 2px;
}
.film-list {
  display: grid;
  gap: 3px;
  margin-inline: -10px;
  grid-template-columns: minmax(0, 1fr);
}
.film-list article {
  min-width: 0;
  position: relative;
  border-radius: 10px;
  transition: background-color 0.16s;
}
.current {
  background: color-mix(in srgb, var(--warm) 78%, var(--paper));
}
.current::before {
  content: '';
  position: absolute;
  inset: 23px auto auto 0;
  height: 30px;
  width: 3px;
  background: var(--red);
  border-radius: 0 3px 3px 0;
}
.film-row {
  width: 100%;
  display: grid;
  align-items: center;
  justify-content: stretch;
  grid-template-columns: 40px minmax(0, 1fr) auto;
  grid-template-rows: 1fr 1fr;
  gap: 4px 11px;
  padding: 8px 10px;
  border-radius: 10px;
  text-align: left;
  font-size: 12.5px;
  line-height: 1.35;
  color: var(--quiet);
  scroll-margin-block: 110px;
}
.poster {
  grid-area: 1/1/3/2;
  width: 100%;
  aspect-ratio: 2/3;
  border-radius: 5px;
  background: var(--wash);
  display: grid;
  place-items: center;
}
.film-row strong {
  grid-area: 1/2;
  align-self: end;
  font-size: 16px;
  font-weight: 620;
  letter-spacing: 0.02em;
  color: var(--ink);
  white-space: nowrap;
  text-overflow: ellipsis;
  overflow: hidden;
}
.meta {
  gap: 7px;
  grid-area: 2/2;
  align-self: start;
  line-height: 18px;
}
.film-row svg {
  width: 15px;
  height: 15px;
  stroke-width: 1.85;
}
.meta .accent {
  margin-left: 3px;
}
.meta .accent svg {
  width: 16px;
  height: 16px;
}
.stock,
.job {
  gap: 7px;
  min-width: 76px;
  white-space: nowrap;
  font-weight: 500;
  line-height: 18px;
}
.stock {
  grid-area: 1/3;
  align-self: end;
  margin-bottom: 1px;
}
.stock svg {
  color: var(--shelf);
}
.stock.alone {
  grid-row: 1/3;
  min-width: auto;
  align-self: center;
  margin: 0;
}
.job {
  grid-area: 2/3;
  align-self: start;
}
.film-row .expand {
  grid-area: 1/4/3/5;
  width: 13px;
  height: 13px;
  transition: transform 0.2s;
  opacity: 0.75;
}
.film-list .film-row.has-formats {
  grid-template-rows: auto auto auto;
}
.has-formats .poster,
.film-row.has-formats .expand {
  grid-row: 1 / 4;
}
.film-row .list-formats {
  grid-area: 3 / 2 / 4 / 4;
}
.film-row[aria-expanded='true'] .expand {
  transform: rotate(90deg);
}
.keys,
.more-results,
.nothing,
.warning {
  color: var(--quiet);
  font-size: 13px;
  margin-block: 16px;
}
.nothing {
  display: grid;
  place-items: center;
  padding-block: 45px;
  gap: 12px;
}
.nothing button,
.more-results {
  min-height: 44px;
}
.more-results {
  width: 100%;
}
.keys {
  gap: 6px;
  font-size: 12px;
}
.keys kbd:last-child {
  margin-left: 9px;
}
.warning button {
  color: var(--signal);
}
aside {
  position: sticky;
  top: calc(clamp(76px, 6.1vw, 98px) + 20px);
  min-width: 0;
}
.film-search:has(.detail-inline:not(.detail-wide)) {
  grid-template-columns: minmax(275px, 34fr) minmax(0, 66fr);
}
.film-search:has(.detail-wide) {
  display: block;
}
.film-search:has(.detail-wide) .titles {
  display: none;
}
.film-search:has(.detail-wide) aside {
  position: static;
}
.picture {
  width: 100%;
  position: relative;
  isolation: isolate;
  display: flex;
  align-items: flex-end;
  justify-content: flex-start;
  text-align: left;
  border-radius: 12px;
  overflow: hidden;
  color: #fffdf7;
  background: #151916;
  min-height: clamp(242px, calc(100dvh - 370px), min(43vw, 570px));
  margin-bottom: 6px;
}
.picture :deep(.scene) {
  z-index: -2;
}
.picture :deep(.shot) {
  object-position: 50% 29%;
}
.picture::after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  background: linear-gradient(174deg, transparent 18%, #0e111324 37%, #0e1112c7 85%, #111312eb);
}
.caption {
  padding: clamp(18px, 2.7vw, 34px);
  max-width: 100%;
  text-shadow: 0 1px 8px #0003;
  font-size: 13px;
}
.caption em {
  font: italic 400 clamp(19px, 2vw, 27px)/1.15 var(--latin);
  opacity: 0.91;
}
.caption strong {
  display: block;
  font: 650 clamp(34px, 4.45vw, 54px)/1.18 var(--serif);
  letter-spacing: -0.03em;
  margin: 5px 0 10px;
}
@media (hover: hover) {
  article:not(.current):hover {
    background: var(--wash);
  }
}
@media (max-width: 985px) {
  .film-search {
    grid-template-columns: minmax(0, 46fr) minmax(0, 54fr);
    gap: 26px;
  }
}
@media (max-width: 800px) {
  .film-search {
    display: block;
  }
  .lookup input {
    font-size: 21px;
  }
  .film-bar {
    min-height: 50px;
  }
  .film-row {
    padding-block: 10px;
    grid-template-columns: 40px minmax(0, 1fr) auto 13px;
  }
  .current::before {
    top: 25px;
  }
  .current {
    scroll-margin-bottom: calc(94px + env(safe-area-inset-bottom));
  }
  .current .film-row {
    grid-template-rows: minmax(28px, auto) minmax(28px, auto);
  }
  .current .film-row strong {
    white-space: normal;
  }
}
@container (max-width:335px) {
  .film-row {
    column-gap: 7px;
    grid-template-columns: 36px minmax(0, 1fr) auto;
    font-size: 12px;
  }
  .film-row[aria-expanded] {
    grid-template-columns: 36px minmax(0, 1fr) auto 12px;
  }
  .film-row strong {
    font-size: 15px;
  }
  .film-bar > div {
    gap: 10px;
  }
  .film-bar button svg {
    display: none;
  }
  .stock,
  .job {
    min-width: 70px;
    gap: 5px;
  }
}
</style>
