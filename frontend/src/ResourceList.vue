<script setup lang="ts">
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpFromLine,
  ArrowUpRight,
  Check,
  ChevronDown,
  ChevronRight,
  Download,
  Search,
  TvMinimal,
  X,
} from '@lucide/vue'
import { classic, imageUrl, request } from './api'
import Notice from './Notice.vue'
import {
  evaluate,
  unknown,
  sortCandidates,
  rank,
  type Preferences,
  type Candidate,
  type Resource,
  type Profile,
} from './resourceScore'
import { useComparisonLibrary, usePreferences } from './resourceData'
import ResourceComparison from './ResourceComparison.vue'
import ResourceGrade from './ResourceGrade.vue'
import ResourceModal from './ResourceModal.vue'
import ResourceProfile from './ResourceProfile.vue'
import ResourceScore from './ResourceScore.vue'
import DownloadConfirm from './DownloadConfirm.vue'

type Results = {
  running: boolean
  failed?: boolean
  title?: string
  year?: string
  backdrop?: string
  items: Resource[]
}
const route = useRoute()
const router = useRouter()
const id = computed(() => String(route.params.id))
const classicPath = computed(() => 'search?search_id=' + id.value)
const { data, error, isFetching, refetch } = useQuery({
  queryKey: ['resources', id],
  queryFn: ({ signal }) => request<Results>('searches/' + id.value, signal),
  refetchInterval: (q) => (!q.state.error && q.state.data?.running ? 2000 : false),
  staleTime: 0,
})
const { preferences, save, saving, message, ready, failed, retry } = usePreferences()
const device = computed(() => {
  const p = preferences.value.profile
  return p ? p.device + ' · ' + p.player : '播放设备'
})
const keyword = ref(''),
  site = ref(''),
  quality = ref(''),
  source = ref(''),
  sort = ref('rank')
const expanded = ref<number>()
const limit = ref(30)
const rows = computed(() => data.value?.items.map((r) => evaluate(r, preferences.value)) || [])
const lookup = computed(() => new Map(rows.value.map((c) => [c.id, c])))
const options = (k: 'site' | 'res' | 'source') =>
  computed(() => [...new Set(rows.value.map((r) => r.specs[k]))])
const sites = options('site'),
  qualities = options('res'),
  sources = options('source')
const matches = computed(() => {
  const words = keyword.value.toLowerCase().trim().split(/\s+/).filter(Boolean)
  const result = rows.value.filter((c) => {
    if (
      (site.value && c.specs.site !== site.value) ||
      (quality.value && c.specs.res !== quality.value) ||
      (source.value && c.specs.source !== source.value)
    )
      return false
    if (!words.length) return true
    const r = c.row
    const text = [
      r.torrent_name,
      r.spec_title,
      r.media,
      r.episode,
      c.group,
      c.primary,
      ...Object.values(c.specs),
    ]
      .join(' ')
      .toLowerCase()
    return words.every((word) => text.includes(word))
  })
  return sortCandidates(result, sort.value)
})
const best = computed(() => {
  const first = rows.value.reduce<Candidate | undefined>(
    (best, item) => (!best || rank(item, best) < 0 ? item : best),
    undefined,
  )
  if (first && !first.missing && first.seeds) return first.id
})
function clearFilters() {
  keyword.value = site.value = quality.value = source.value = ''
}
function releaseParts(name: string) {
  return name.split(/(?<=\.)(?!\d(?:\.|-|$)|26[45](?:\.|-|$))/)
}
function metadata(c: Candidate) {
  return [c.specs.codec, c.specs.hdr, c.specs.audio, c.specs.subs].filter((v) => v !== unknown).join(' · ')
}

const ids = ref<number[]>([])
const activeId = ref<number>()
const scoreId = ref<number>()
const pendingId = ref<number>()
const profile = ref(false)
const replacing = ref(false)
const picks = computed(() => ids.value.map((n) => lookup.value.get(n)).filter((v): v is Candidate => !!v))
const active = computed(() => picks.value.find((c) => c.id === activeId.value) || picks.value[0])
const pending = computed(() => lookup.value.get(pendingId.value!))
const scored = computed(() => lookup.value.get(scoreId.value!))
const other = computed(() =>
  picks.value.length === 2 && ids.value.includes(scoreId.value!)
    ? picks.value.find((c) => c.id !== scoreId.value)
    : undefined,
)
const confirming = computed(() =>
  route.query.view === 'download' ? lookup.value.get(Number(route.query.pick)) : undefined,
)
const fromComparison = computed(() => route.query.origin === 'compare' && !!active.value)
const comparing = computed(
  () => (route.query.view === 'compare' || (!!confirming.value && fromComparison.value)) && !!active.value,
)
function confirmDownload(c: Candidate) {
  router.push({
    path: route.path,
    query: {
      ...route.query,
      view: 'download',
      pick: String(c.id),
      origin: comparing.value ? 'compare' : 'list',
    },
  })
}
const {
  shelf,
  index,
  retry: retryLibrary,
} = useComparisonLibrary(
  computed(() => confirming.value || scored.value || (comparing.value ? active.value : undefined)),
)
const alternatives = computed(() =>
  rows.value.filter((c) => !ids.value.includes(c.id) && c.target === active.value?.target).sort(rank),
)
function toggle(c: Candidate) {
  if (ids.value.includes(c.id)) {
    ids.value = ids.value.filter((n) => n !== c.id)
    if (activeId.value === c.id) activeId.value = ids.value[0]
  } else if (picks.value.length === 2 || (active.value && c.target !== active.value.target)) {
    pendingId.value = c.id
  } else {
    ids.value.push(c.id)
    activeId.value ??= c.id
  }
}
function startOver(c: Candidate) {
  ids.value = [c.id]
  activeId.value = c.id
  closeSwap()
}
function replace(old: number, c: Candidate) {
  ids.value = ids.value.map((n) => (n === old ? c.id : n))
  if (activeId.value === old) activeId.value = c.id
  closeSwap()
}
function closeSwap() {
  pendingId.value = undefined
  replacing.value = false
}
function compare() {
  if (!active.value) return
  router.push({ path: route.path, query: { ...route.query, view: 'compare' } })
}
function back() {
  closeSwap()
  router.back()
}
function keydown(e: KeyboardEvent) {
  if (
    e.key === 'Escape' &&
    (comparing.value || confirming.value) &&
    !e.defaultPrevented &&
    !document.querySelector('dialog[open]')
  )
    back()
}
onMounted(() => {
  // A fresh tab has no selection. Do not put it into comparison mode on
  // the first checkbox click or let Back navigate to an unrelated page.
  if (route.query.view === 'compare' || route.query.view === 'download')
    router.replace({ query: { ...route.query, view: undefined, pick: undefined, origin: undefined } })
  document.addEventListener('keydown', keydown)
})
onUnmounted(() => document.removeEventListener('keydown', keydown))
watch(id, () => {
  clearFilters()
  closeSwap()
  ids.value = []
  scoreId.value = activeId.value = undefined
  profile.value = false
  sort.value = 'rank'
})
watch([id, keyword, site, quality, source, sort], () => {
  expanded.value = undefined
  limit.value = 30
})
watch(
  () => route.query.view,
  () => {
    scoreId.value = undefined
    profile.value = false
    closeSwap()
  },
)
function showScore(n: number) {
  message.value = ''
  scoreId.value = n
}
function showProfile() {
  message.value = ''
  profile.value = true
}
async function saveProfile(value: Profile) {
  if (await save({ profile: value })) profile.value = false
}
function weight(n: Preferences['weight']) {
  save({ weight: n })
}
</script>
<template>
  <section class="rc" data-resource-list>
    <DownloadConfirm
      v-if="confirming"
      :key="confirming.id"
      :search="id"
      :item="confirming"
      :shelf="shelf"
      :backdrop="data?.backdrop"
      :title="data?.title"
      :year="data?.year"
      :from-comparison="fromComparison"
      @back="back"
    />
    <div v-show="!confirming">
      <div class="headline" :class="{ comparing }">
        <img
          v-if="imageUrl(data?.backdrop)"
          :key="data?.backdrop"
          :src="imageUrl(data?.backdrop)"
          alt=""
          @error="($event.target as HTMLImageElement).hidden = true"
        />
        <div>
          <RouterLink v-if="!comparing" :to="{ path: '/resources', query: route.query }"
            ><ArrowLeft />搜索历史</RouterLink
          >
          <span v-else class="step">版本比较</span>
          <h1>
            {{ data?.title || '资源搜索' }} <small>{{ data?.year }}</small>
          </h1>
          <div
            class="summary"
            v-if="comparing && active"
            :class="{ count: !(active.row.media || active.row.episode) }"
          >
            {{
              [active.row.media, active.row.episode].filter(Boolean).join(' ') ||
              '已选 ' + picks.length + ' 个候选'
            }}
          </div>
          <div class="summary" role="status" v-else-if="rows.length">
            {{ sites.length }} 个站点 · {{ rows.length }} 条资源
            <a :href="classic(classicPath)">原版结果 <ArrowUpRight /></a>
          </div>
        </div>
        <button
          v-if="rows.length"
          class="device"
          :disabled="!ready"
          @click="showProfile"
          aria-label="播放设备与播放器"
        >
          <TvMinimal />{{ device }}<ChevronDown />
        </button>
      </div>
      <p v-if="failed" class="error" role="alert">未能读取偏好设置 <button @click="retry()">重试</button></p>
      <ResourceComparison
        v-if="comparing && active"
        :active="active"
        :items="picks"
        :best="best"
        @next="confirmDownload(active)"
        :shelf="shelf"
        v-model:version="index"
        @back="back"
        @change="replacing = true"
        @score="showScore"
        @pick="activeId = $event"
        @retry="retryLibrary()"
      />
      <div v-show="!comparing">
        <div class="controls" v-show="rows.length">
          <label class="find-release"
            ><Search /><input
              type="search"
              v-model="keyword"
              aria-label="在结果中搜索"
              placeholder="筛选发布名、制作组…"
          /></label>
          <resource-titles />
          <div class="filters">
            <select v-model="site" aria-label="站点">
              <option value="">全部站点</option>
              <option v-for="s in sites" :key="s">{{ s }}</option>
            </select>
            <select v-model="quality" aria-label="画质">
              <option value="">全部画质</option>
              <option v-for="q in qualities" :key="q">{{ q }}</option>
            </select>
            <select v-model="source" aria-label="片源">
              <option value="">全部片源</option>
              <option v-for="s in sources" :key="s">{{ s }}</option>
            </select>
            <select v-model="sort" aria-label="排序方式">
              <option value="rank">推荐优先</option>
              <option value="seeds">做种最多</option>
              <option value="small">体积最小</option>
              <option value="large">体积最大</option>
              <option value="original">原始顺序</option>
            </select>
          </div>
        </div>
        <p v-if="data?.running && !error" class="notice" role="status">
          <span class="loading" />正在检索站点…
        </p>
        <Notice
          v-else-if="!rows.length"
          :busy="isFetching"
          :error="error"
          :empty="data?.failed ? '搜索失败，请重新搜索' : '没有可用资源，或记录已过期'"
          @retry="refetch()"
        />
        <div v-else-if="!matches.length" class="notice" role="status">
          没有符合条件的资源<button class="link" @click="clearFilters">清除筛选</button>
        </div>
        <template v-else>
          <div class="results headings">
            <span />
            <span
              ><span data-title="release">完整发布名</span><span data-title="specs">资源规格</span> ·
              {{ matches.length }} 条</span
            >
            <span>站点</span><span class="num">大小</span><span class="num">做种</span
            ><span class="num">推荐分</span>
          </div>
          <article
            v-for="c in matches.slice(0, limit)"
            :key="c.id"
            class="results"
            :class="{ marked: ids.includes(c.id) }"
          >
            <button
              class="add"
              :aria-pressed="ids.includes(c.id)"
              :aria-label="(ids.includes(c.id) ? '移除 ' : '加入对比 ') + c.title"
              @click="toggle(c)"
            >
              <i class="rc-radio"><Check v-if="ids.includes(c.id)" /></i>
            </button>
            <button
              class="identity"
              :aria-expanded="expanded === c.id"
              @click="expanded = expanded === c.id ? undefined : c.id"
            >
              <span v-if="c.row.media || c.row.episode" class="episode"
                >{{ c.row.media }} {{ c.row.episode }}</span
              >
              <strong>
                <span data-title="release"
                  ><template v-for="(part, i) in releaseParts(c.row.torrent_name)" :key="i"
                    ><wbr v-if="i" />{{ part }}</template
                  ></span
                >
                <span data-title="specs">{{ c.primary }}</span>
              </strong>
              <span class="meta">
                <b v-if="c.row.downloadvalue != null && c.row.downloadvalue < 1">{{
                  c.row.downloadvalue === 0 ? '免费' : Math.round(c.row.downloadvalue * 100) + '%'
                }}</b>
                <span data-title="release">{{ metadata(c) }}</span>
                <span data-title="specs">{{
                  [c.group, c.specs.codec, c.specs.subs].filter((v) => v && v !== unknown).join(' · ')
                }}</span>
              </span>
              <span v-if="expanded === c.id" class="reveal">
                <span data-title="release">{{
                  c.row.spec_title === c.row.torrent_name ? '暂无解析规格' : c.row.spec_title
                }}</span>
                <span data-title="specs">{{ c.row.torrent_name }}</span>
              </span>
              <span class="sub"
                >{{ c.specs.site }} · {{ c.specs.size }} <ArrowUpFromLine />{{ c.specs.seeds }} 做种</span
              >
            </button>
            <span class="wide">{{ c.specs.site }}</span><span class="num wide">{{ c.specs.size }}</span
            ><span class="num wide">{{ c.specs.seeds }}</span>
            <ResourceGrade class="num" :item="c" :best="best" @click="showScore(c.id)" />
            <button
              class="download"
              :class="{ open: expanded === c.id }"
              @click="confirmDownload(c)"
              :aria-label="'确认下载 ' + c.row.torrent_name"
              title="确认下载"
            >
              <Download /><span>确认下载</span>
            </button>
          </article>
          <button v-if="matches.length > limit" class="more link" @click="limit += 30">
            显示更多 · 还有 {{ matches.length - limit }} 条 <ChevronDown />
          </button>
        </template>
        <div v-if="rows.length" class="rc-actions">
          <div class="picked" aria-live="polite">
            <small>已选 {{ picks.length }} / 2</small>
            <button v-for="c in picks" :key="c.id" :aria-label="'移除候选 ' + c.short" @click="toggle(c)">
              <span>{{ c.short }}</span><X />
            </button>
          </div>
          <button class="rc-main" :disabled="!picks.length" @click="compare">比较版本<ArrowRight /></button>
        </div>
      </div>
    </div>
    <ResourceScore
      v-if="scored"
      :item="scored"
      :shelf="shelf"
      :other="other"
      :busy="saving || !ready"
      :error="failed ? '偏好加载失败' : message"
      :weight="preferences.weight"
      :device="device"
      @close="scoreId = undefined"
      @profile="showProfile"
      @switch="showScore"
      @weight="weight"
      @retry="retryLibrary()"
    />
    <ResourceProfile
      v-if="profile"
      :profile="preferences.profile"
      :busy="saving || !ready"
      :error="message"
      @close="profile = false"
      @save="saveProfile"
    />
    <ResourceModal v-if="pending && active" title="替换哪个版本？" @close="closeSwap">
      <p>加入 {{ pending.title }} · {{ pending.specs.size }}</p>
      <template v-if="pending.target === active.target">
        <button v-for="c in picks" class="option" :key="c.id" @click="replace(c.id, pending)">
          <span
            >{{ c.title }}<small>{{ c.specs.site }} · {{ c.specs.size }}</small></span
          ><ChevronRight />
        </button>
      </template>
      <template v-else>
        <p>仅可比较同一影片或相同季集范围的版本。</p>
        <button class="rc-main" @click="startOver(pending)">清空已选并加入</button>
      </template>
    </ResourceModal>
    <ResourceModal v-if="replacing && active" :title="'替换 ' + active.short" @close="closeSwap">
      <button
        v-for="c in alternatives.slice(0, 30)"
        :key="c.id"
        class="option"
        @click="replace(active.id, c)"
      >
        <span
          >{{ c.title
          }}<small
            >{{ c.specs.site }} · {{ c.specs.hdr }} · {{ c.specs.audio }} · {{ c.specs.size }}</small
          ></span
        >
        <b>{{ c.grade }}</b><ChevronRight />
      </button>
      <p v-if="!alternatives.length">没有其他匹配的候选</p>
      <button class="more" @click="back">查看全部资源<ArrowRight /></button>
    </ResourceModal>
  </section>
</template>

<style>
.rc {
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}
.rc button:disabled {
  opacity: 0.52;
  cursor: default;
}
.rc-radio {
  display: inline-grid;
  place-items: center;
  width: 19px;
  height: 19px;
  flex: none;
  border: 1.5px solid var(--soft);
  border-radius: 50%;
}
[aria-pressed='true'] > .rc-radio {
  border-color: var(--red);
  background: var(--red);
  color: var(--paper);
}
.rc-radio svg.lucide {
  width: 13px;
  height: 13px;
  stroke-width: 3;
}
.rc-actions,
.rc-toolbar,
.rc-toolbar > div {
  display: flex;
  align-items: center;
  gap: 20px;
  justify-content: space-between;
}
.rc-toolbar {
  padding: 5px 0 11px;
}
.rc-toolbar button,
.rc-actions > button {
  min-height: 42px;
}
.rc-toolbar button:hover,
.rc-actions > button:not(.rc-main):hover {
  color: var(--signal);
}
.rc-switch i {
  display: inline-flex;
  border-radius: 50px;
  background: var(--soft);
  padding: 3px;
  width: 32px;
  transition: background 0.2s;
}
.rc-switch i:before {
  content: '';
  width: 13px;
  height: 13px;
  border-radius: 100%;
  background: var(--panel);
  transition: transform 0.2s;
}
.rc-switch[aria-checked='true'] i {
  background: var(--signal);
}
.rc-switch[aria-checked='true'] i:before {
  transform: translateX(13px);
}
.rc-actions {
  position: sticky;
  bottom: 0;
  z-index: 2;
  padding: 14px 0;
  background: color-mix(in srgb, var(--paper) 95%, transparent);
  backdrop-filter: blur(16px);
  border-top: 1px solid var(--line);
}
.rc-main {
  background: var(--ink);
  color: var(--paper);
  font-weight: 550;
  min-height: 44px;
  padding: 0 20px;
  border-radius: 12px;
  flex: none;
}
.rc-main:not(:disabled):hover {
  background: var(--signal);
}
.rc :is(article, table) :is(button, a) {
  scroll-margin-block: 110px;
}
.rc-actions :is(button, a) {
  scroll-margin: 0;
}
@media (max-width: 800px) {
  .rc :is(article, table) :is(button, a) {
    scroll-margin-bottom: 165px;
  }
  .rc-toolbar,
  .rc-toolbar > div,
  .rc-actions {
    gap: 12px;
    font-size: 13px;
  }
  .rc-actions {
    bottom: calc(78px + env(safe-area-inset-bottom));
    padding: 10px 0;
    background: var(--paper);
  }
  .rc-actions::after {
    position: absolute;
    content: '';
    inset: 100% 0 auto;
    height: 22px;
    background: linear-gradient(var(--paper), transparent);
    pointer-events: none;
  }
  .rc-main {
    padding-inline: 15px;
  }
}
@media (max-width: 425px) {
  .rc-toolbar,
  .rc-toolbar > div,
  .rc-actions {
    gap: 6px;
  }
  .rc-toolbar button,
  .rc-actions > :is(button, a) {
    gap: 5px;
  }
  .rc-main {
    padding-inline: 11px;
  }
}
</style>
<style scoped>
.headline {
  position: relative;
  isolation: isolate;
  min-height: 132px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  color: var(--quiet);
  font-size: 13px;
  margin-bottom: 12px;
}
.headline img {
  position: absolute;
  inset: 0 0 0 auto;
  width: 74%;
  height: 100%;
  z-index: -1;
  object-position: 50% 19%;
  mask-image:
    linear-gradient(to right, transparent, #000 48%, transparent),
    linear-gradient(to bottom, transparent, #000 15%, #000 60%, transparent);
  mask-composite: intersect;
}
.headline > div {
  min-width: 0;
  text-shadow: 0 0 12px var(--paper);
}
.headline h1 {
  font: 600 clamp(30px, 3.2vw, 48px)/1.2 var(--serif);
  margin: 10px 0;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.headline h1 small {
  font: 400 14px system-ui;
}
.summary,
.controls,
.find-release,
.filters,
.picked,
.meta,
.sub {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.headline a:hover,
.option:hover,
.add:hover,
.download:hover,
.error {
  color: var(--signal);
}
.device {
  padding: 0 13px;
  min-height: 40px;
  color: var(--ink);
  border: 1px solid var(--line);
  border-radius: 24px;
  background: var(--panel);
  flex: none;
}
.controls {
  padding: 10px 0 16px;
  border-bottom: 1px solid var(--line);
}
.find-release,
select {
  border-radius: 10px;
  padding: 0 11px;
  height: 38px;
  color: var(--ink);
  background: var(--wash);
  font: inherit;
  font-size: 13px;
  min-width: 0;
  border: 0;
}
select {
  max-width: 160px;
  cursor: pointer;
}
.find-release {
  flex: 1 1 162px;
  max-width: 370px;
  color: var(--quiet);
  flex-wrap: nowrap;
}
.find-release input {
  flex: 1;
  color: var(--ink);
  outline: none;
}
.find-release:focus-within {
  outline: 2px solid var(--signal);
}
.filters {
  order: 1;
  flex: 1;
  flex-wrap: nowrap;
  gap: 7px;
}
resource-titles {
  order: 2;
  margin-left: auto;
}
.results {
  display: grid;
  grid-template-columns: 38px minmax(0, 1fr) 12% 88px 65px 76px 40px;
  gap: 10px;
  align-items: center;
  overflow-wrap: anywhere;
}
.headings {
  color: var(--quiet);
  height: 42px;
  font-size: 13px;
}
.num {
  justify-self: end;
}
article {
  border-top: 1px solid var(--line);
  transition: background 0.16s;
}
article.marked {
  background: color-mix(in srgb, var(--warm) 65%, var(--paper));
}
.add,
.download {
  align-self: stretch;
  min-height: 42px;
}
.download {
  color: var(--quiet);
}
.download span,
.sub {
  display: none;
}
.identity {
  display: block;
  text-align: left;
  padding: 14px 0;
  line-height: 1.5;
}
.identity strong {
  font-size: 15px;
}
.identity:hover strong {
  color: var(--signal);
}
.episode,
.reveal,
.meta,
.sub {
  color: var(--quiet);
  font-size: 13px;
}
.meta {
  margin-top: 3px;
  gap: 6px;
}
.meta b {
  color: var(--signal);
  font-size: 12px;
}
.episode,
.reveal {
  display: block;
}
.reveal {
  padding-top: 8px;
  color: var(--ink);
}
.more {
  margin: 18px auto;
  display: flex;
}
.picked {
  min-width: 0;
  flex-wrap: nowrap;
}
.picked small {
  flex: none;
}
.picked button {
  font-size: 13px;
  padding: 0 12px;
  background: var(--wash);
  border-radius: 20px;
  min-height: 34px;
}
.picked button span {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.picked button svg {
  width: 14px;
}
.option {
  display: flex;
  justify-content: space-between;
  width: 100%;
  border-top: 1px solid var(--line);
  padding: 14px 0;
  text-align: left;
  overflow-wrap: anywhere;
}
.option span {
  flex: 1;
}
.option small {
  display: block;
  margin-top: 3px;
}
dialog p {
  margin: 14px 0;
  overflow-wrap: anywhere;
}
@media (max-width: 1080px) {
  .filters {
    order: 3;
    flex-basis: 100%;
  }
  .filters select {
    flex: 1;
    max-width: none;
  }
  .results {
    grid-template-columns: 34px minmax(0, 1fr) 11% 78px 52px 62px 36px;
  }
}
@media (max-width: 800px) {
  .headline.comparing {
    min-height: 68px;
    margin-bottom: 0;
  }
  .comparing .count,
  .comparing .step {
    display: none;
  }
  .comparing h1 {
    font-size: 26px;
  }
  .headline {
    min-height: 114px;
    margin-bottom: 5px;
    flex-wrap: wrap;
  }
  .headline img {
    width: 80%;
    opacity: 0.55;
  }
  .device {
    font-size: 12px;
    padding: 0 10px;
    gap: 5px;
  }
  .controls {
    gap: 9px;
    border: 0;
    padding: 4px 0 12px;
  }
  .find-release,
  select {
    height: 42px;
  }
  .find-release {
    flex: 1 1 120px;
    padding-inline: 8px;
    gap: 6px;
  }
  .filters {
    gap: 5px;
  }
  .filters select {
    font-size: 12px;
    padding-inline: 5px;
  }
  .results {
    grid-template-columns: 33px minmax(0, 1fr) 58px;
    column-gap: 6px;
    row-gap: 0;
    padding-right: 4px;
  }
  .headings,
  .wide,
  .download {
    display: none;
  }
  .download.open {
    grid-column: 2/-1;
    display: flex;
    justify-self: start;
    font-size: 13px;
    color: var(--signal);
    margin-bottom: 6px;
  }
  .download span {
    display: inline;
  }
  .identity {
    padding-block: 13px;
  }
  .identity strong {
    font-size: 14px;
  }
  .meta,
  .sub {
    font-size: 12px;
    gap: 4px;
  }
  .sub {
    display: flex;
    margin-top: 4px;
  }
  .sub svg {
    width: 13px;
    height: 13px;
    margin-left: 4px;
  }
  .picked {
    gap: 5px;
  }
  .picked button {
    font-size: 12px;
    min-height: 38px;
    gap: 3px;
    padding: 0 8px;
  }
}
@media (max-width: 530px) {
  .headline > div {
    max-width: 100%;
  }
  .headline {
    display: block;
    min-height: 100px;
  }
  .headline > div > a {
    min-height: 38px;
  }
  .headline h1 {
    margin-top: 6px;
  }
  .comparing .step {
    display: inline-flex;
    min-height: 34px;
    align-items: center;
  }
  .headline.comparing h1 {
    margin: 2px 0 4px;
  }
  .device {
    position: absolute;
    top: 0;
    right: 0;
    max-width: 65%;
    border: none;
    min-height: 38px;
  }
  .picked:has(button) small {
    display: none;
  }
}
@media (max-width: 385px) {
  .filters {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
  .filters select {
    width: 100%;
    padding-inline: 10px;
  }
  .find-release {
    max-width: none;
    flex-basis: 100%;
  }
  resource-titles {
    margin-left: 0;
  }
}
</style>
