<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch, nextTick } from 'vue'
import { useQueryClient } from '@tanstack/vue-query'
import {
  ArrowDownToLine,
  ArrowLeft,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleCheck,
  CircleHelp,
  Download,
  FileText,
  Files,
  Layers2,
  ListFilter,
  RefreshCw,
  Replace,
  Search,
  X,
} from '@lucide/vue'
import { request } from './api'
import SubtitlePreferences from './SubtitlePreferences.vue'
import { useSubtitlePreferences } from './useSubtitlePreferences'
import {
  defaults,
  initialChoice,
  languageMatches,
  languages,
  mayWrite,
  type SaveChoice,
} from './subtitleChoices'
import type { ShelfItem, Edition } from './library'
import type { Holdings } from './filmDetail'
import {
  filterTracks,
  language,
  trackNote,
  type Candidate,
  type Output,
  type SubtitleListing,
  type Track,
} from './subtitles'

const props = defineProps<{ film: ShelfItem; version: Edition; season: number; episode: number }>()
// The parent remounts this panel for every file, including a different episode of one video.
const target = {
  kind: props.film.type,
  mid: String(props.film.tmdbid || 'local'),
  item: props.film.item_id,
  season: props.season,
  episode: props.episode,
  key: props.version.file_key,
}
const cache = useQueryClient()
const { preferences, pending: loadingPrefs } = useSubtitlePreferences()
const duplicate = ref(defaults.duplicate)
const controller = new AbortController()
onBeforeUnmount(() => controller.abort())
const screens = { list: '字幕管理', detail: '字幕详情', search: '搜索字幕', review: '确认下载' }
const screen = ref<keyof typeof screens>('list')
const heading = ref<HTMLElement>()
const pending = ref('')
const error = ref('')
const notice = ref('')
const ready = ref(false)
const reason = ref('')
const known = ref(false)
const tracks = ref<Track[]>([])
const selected = ref<Track>()
const mode = ref(0)
const keyword = ref('')
const page = ref(1)
const pageSize = 6
const counts = computed(() => {
  const external = tracks.value.filter((t) => t.external).length
  return [tracks.value.length, external, tracks.value.length - external]
})
const filtered = computed(() => filterTracks(tracks.value, mode.value, keyword.value))
const pages = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize)))
const start = computed(() => (page.value - 1) * pageSize)
watch([mode, keyword], () => (page.value = 1))
watch(screen, async () => {
  await nextTick()
  heading.value?.focus({ preventScroll: true })
})

const candidates = ref<Candidate[]>([])
const candidate = ref<Candidate>()
const lang = ref('all')
const format = ref('')
function resetFilters() {
  lang.value='all'
  format.value=''
}
const results = computed(() =>
  candidates.value.filter(
    (c) =>
      (lang.value.startsWith('exact:')
        ? c.language === lang.value.slice(6)
        : languageMatches(c.language, lang.value)) &&
      (!format.value || c.format === format.value),
  ),
)
const options = ref<Output[]>([])
const slot = ref(0)
function candidateSummary(row: Candidate) {
  const code = target.episode
    ? 'S' + String(target.season).padStart(2, '0') + 'E' + String(target.episode).padStart(2, '0')
    : ''
  return row.release ? [code, row.release, row.rate || '帧率未知'].filter(Boolean).join(' · ') : row.name
}
const plan = computed(() => options.value[slot.value])
const choice = ref<SaveChoice>('copy')
const replace = computed(() => choice.value === 'replace')
const confirmed = ref(false)
const checkAgain = ref(false)
watch(
  plan,
  (value) => {
    choice.value = initialChoice(value, duplicate.value)
    confirmed.value = false
  },
  { flush: 'sync' },
)
watch(
  choice,
  () => {
    confirmed.value = false
  },
  { flush: 'sync' },
)
function inspect(track: Track) {
  selected.value = track
  screen.value = 'detail'
  notice.value = ''
}
function recheck() {
  selected.value = undefined
  screen.value = 'list'
  ready.value = false
  load()
}
function back() {
  if (pending.value) return
  error.value = ''
  if (screen.value === 'review') screen.value = 'search'
  else if (screen.value === 'search' && selected.value) screen.value = 'detail'
  else {
    selected.value = undefined
    screen.value = 'list'
  }
}
async function action<T>(operation: string, extra: Record<string, unknown> = {}) {
  if (pending.value) return
  pending.value = operation
  error.value = ''
  try {
    return await request<T>('library/subtitles/' + operation, controller.signal, { ...target, ...extra })
  } catch (e) {
    if (!controller.signal.aborted) error.value = (e as Error).message
  } finally {
    pending.value = ''
  }
}
async function load() {
  const listing = await action<SubtitleListing>('list')
  if (!listing) return
  ready.value = true
  tracks.value = listing.tracks
  known.value = listing.known
  reason.value = listing.reason
  page.value = 1
  // Keep the file view in sync while the media server still has its previous index.
  const subs = listing.known || listing.tracks.length ? listing.tracks : null
  cache.setQueriesData<Holdings>({ queryKey: ['film-library', target.kind, target.mid] }, (stock) => {
    if (!stock) return stock
    const update = (versions: Holdings['versions']) =>
      versions.map((v) => (v.file_key === target.key ? { ...v, subtitles: subs } : v))
    if (!target.episode) return { ...stock, versions: update(stock.versions) }
    const list = stock.episodes[target.episode]
    if (!list) return stock
    return { ...stock, episodes: { ...stock.episodes, [target.episode]: update(list) } }
  })
}
async function search() {
  notice.value = ''
  screen.value = 'search'
  format.value = ''
  lang.value = preferences.value?.language || defaults.language
  duplicate.value = preferences.value?.duplicate || defaults.duplicate
  candidates.value = []
  const data = await action<{ results: Candidate[] }>('search')
  if (data) candidates.value = data.results
}
async function review(row: Candidate) {
  candidate.value = row
  const data = await action<{ options: Output[] }>('preview', { candidate: row.candidate })
  if (!data) return
  options.value = data.options
  slot.value = 0
  choice.value = initialChoice(plan.value, duplicate.value)
  confirmed.value = checkAgain.value = false
  screen.value = 'review'
}
async function save() {
  if (!plan.value || checkAgain.value || !mayWrite(plan.value, choice.value, confirmed.value)) return
  const saved = await action<{ file: string; replaced: boolean }>('save', {
    ticket: plan.value.ticket,
    mode: replace.value ? 'replace' : 'copy',
    confirmed: replace.value && confirmed.value,
  })
  if (!saved) {
    checkAgain.value = true
    return
  }
  notice.value = (saved.replaced ? '已替换外挂字幕' : '已添加外挂字幕') + ' · ' + saved.file
  mode.value = 1
  keyword.value = ''
  selected.value = undefined
  screen.value = 'list'
  ready.value = false
  await load()
}
load()
</script>
<template>
  <section class="cc-panel" aria-label="字幕管理" :aria-busy="!!pending">
    <header class="cc-heading lib-flex">
      <button
        v-if="screen !== 'list'"
        data-cc-back
        class="lib-icon"
        aria-label="返回"
        :disabled="!!pending"
        @click="back"
      >
        <ArrowLeft />
      </button>
      <h1 ref="heading" tabindex="-1">{{ screens[screen] }}</h1>
      <button
        v-if="screen === 'list' && ready && !reason"
        class="lib-primary"
        :disabled="!!pending || loadingPrefs"
        @click="search"
      >
        <Search />搜索字幕
      </button>
      <em v-if="screen === 'search'">Assrt</em>
    </header>
    <div v-if="notice" class="cc-toast lib-flex" role="status">
      <CircleCheck /><span>{{ notice }}</span
      ><button class="lib-icon" aria-label="关闭提示" @click="notice = ''"><X /></button>
    </div>
    <p v-if="error" class="lib-hint cc-warn" role="alert">
      {{ error }}
      <button v-if="screen === 'list'" @click="load"><RefreshCw />重新核对</button>
      <button v-if="screen === 'search'" @click="search"><RefreshCw />重新搜索</button>
    </p>
    <div v-if="pending && pending !== 'save'" role="status" class="cc-busy">
      <RefreshCw class="lib-spinning" />{{
        pending === 'search'
          ? '正在搜索 Assrt…'
          : pending === 'preview'
            ? '正在核对字幕文件…'
            : '正在读取字幕…'
      }}
    </div>
    <template v-else-if="screen === 'list' && ready">
      <SubtitlePreferences :video="version.file" />
      <div class="cc-tabs r9-section-tabs" role="group" aria-label="字幕来源">
        <button
          v-for="(name, i) of ['全部', '外挂', '内嵌']"
          :key="i"
          :aria-pressed="mode === i"
          @click="mode = i"
        >
          {{ name }}<small>{{ counts[i] }}</small>
        </button>
      </div>
      <div class="lib-input r9-search cc-input">
        <ListFilter /><input
          v-model="keyword"
          type="search"
          aria-label="筛选已有字幕"
          placeholder="筛选语言、格式或文件名"
          maxlength="100"
        />
      </div>
      <p v-if="!known" class="lib-hint">媒体服务器尚未提供完整的字幕信息。</p>
      <p v-if="reason" class="lib-hint">{{ reason }}</p>
      <div aria-live="polite">
        <button
          v-for="(track, i) in filtered.slice(start, start + pageSize)"
          :key="start + i"
          class="cc-row"
          @click="inspect(track)"
        >
          <span class="cc-name"
            ><strong>{{ language(track) }}</strong
            ><small>{{ trackNote(track) }}</small></span
          >
          <span class="cc-format">{{ track.format || '未知' }}</span>
          <span class="cc-type" :class="{ 'cc-out': track.external }"
            ><FileText v-if="track.external" /><Layers2 v-else />{{ track.external ? '外挂' : '内嵌' }}</span
          >
          <ChevronRight />
        </button>
        <p v-if="!filtered.length && (known || keyword)" class="cc-empty">
          {{
            keyword
              ? '没有匹配的字幕'
              : mode
                ? '没有' + (mode === 1 ? '外挂' : '内嵌') + '字幕'
                : '这个版本还没有字幕'
          }}
        </p>
      </div>
      <div v-if="pages > 1" class="cc-pages lib-flex">
        <small
          >{{ start + 1 }} – {{ Math.min(start + pageSize, filtered.length) }} /
          {{ filtered.length }} 条</small
        >
        <button class="lib-icon" aria-label="上一页字幕" :disabled="page === 1" @click="page--">
          <ChevronLeft />
        </button>
        <small>{{ page }} / {{ pages }}</small>
        <button class="lib-icon" aria-label="下一页字幕" :disabled="page === pages" @click="page++">
          <ChevronRight />
        </button>
      </div>
    </template>
    <template v-else-if="screen === 'detail' && selected">
      <dl class="cc-lines">
        <div>
          <dt>语言</dt>
          <dd>
            {{ language(selected) }}<small>{{ trackNote(selected) }}</small>
          </dd>
        </div>
        <div>
          <dt>来源</dt>
          <dd>{{ selected.external ? '外挂文件' : '内嵌轨道 · 只读' }}</dd>
        </div>
        <div>
          <dt>格式</dt>
          <dd>{{ selected.format || '未知' }}</dd>
        </div>
        <div>
          <dt>轨道</dt>
          <dd>{{ selected.label }}</dd>
        </div>
        <div>
          <dt>视频文件</dt>
          <dd>{{ version.file || '未提供' }}</dd>
        </div>
        <div v-if="selected.file">
          <dt>字幕文件</dt>
          <dd>{{ selected.file }}</dd>
        </div>
      </dl>
      <div v-if="!reason" class="cc-confirm lib-flex">
        <button class="lib-primary" :disabled="loadingPrefs" @click="search"><Search />搜索其他字幕</button>
      </div>
    </template>
    <template v-else-if="screen === 'search'">
      <div class="cc-filters lib-flex">
        <select v-model="lang" aria-label="字幕语言">
          <option v-for="(label, value) of languages" :key="value" :value="value">{{ label }}</option>
          <option
            v-for="name of new Set(
              candidates.map((c) => c.language).filter((name) => !Object.values(languages).includes(name)),
            )"
            :key="name"
            :value="'exact:' + name"
          >
            {{ name }}
          </option>
        </select>
        <select v-model="format" aria-label="字幕格式">
          <option value="">全部格式</option>
          <option v-for="name of new Set(candidates.map((c) => c.format))" :key="name">{{ name }}</option>
        </select>
        <small>{{ results.length }} 条</small>
      </div>
      <button v-for="row of results" :key="row.candidate" class="cc-row cc-candidate" @click="review(row)">
        <span class="cc-name">
          <span class="lib-flex"
            ><strong>{{ row.language }} · {{ row.format }}</strong
            ><span :class="row.match ? 'cc-match' : 'cc-type'"
              ><Check v-if="row.match" /><CircleHelp v-else />{{ row.match ? '片源相符' : '待核对' }}</span
            ></span
          >
          <small>{{ candidateSummary(row) }}</small>
          <small
            v-if="
              row.release &&
              results.some(
                (other) =>
                  other !== row &&
                  other.language === row.language &&
                  other.format === row.format &&
                  other.release === row.release,
              )
            "
            >{{ row.name }}</small
          > </span
        ><span class="cc-get"><ArrowDownToLine /></span>
      </button>
      <p v-if="!results.length && !error" class="cc-empty">
        {{ candidates.length ? '没有符合条件的字幕' : 'Assrt 没有找到可用字幕' }}
        <button
          v-if="candidates.length"
          @click="resetFilters"
        >
          清空筛选
        </button>
        <button v-else @click="search"><RefreshCw />重新搜索</button>
      </p>
      <p v-if="results.length" class="lib-hint">按发布名核对片源，时间轴可能有偏差。</p>
    </template>
    <template v-else-if="screen === 'review' && plan && candidate">
      <dl class="cc-lines">
        <div>
          <dt>视频文件</dt>
          <dd>{{ version.file }}</dd>
        </div>
        <div>
          <dt>字幕</dt>
          <dd>
            {{ candidate.language }} · {{ candidate.format }}<small>Assrt · {{ candidate.name }}</small>
          </dd>
        </div>
        <div>
          <dt>字幕文件</dt>
          <dd>
            <select v-if="options.length > 1" v-model="slot" aria-label="选择字幕文件" :disabled="!!pending">
              <option v-for="(o, i) of options" :key="i" :value="i">{{ o.file }}</option></select
            ><span v-else>{{ plan.file }}</span>
          </dd>
        </div>
        <div v-if="!plan.replace">
          <dt>保存为</dt>
          <dd>{{ plan.copy }}<small>与视频保存在同一目录</small></dd>
        </div>
      </dl>
      <p v-if="!candidate.match" class="cc-warn lib-flex"><CircleHelp />请核对字幕和视频的版本。</p>
      <template v-if="plan.replace">
        <p class="cc-warn lib-flex"><Files />已有同名外挂字幕</p>
        <div class="lib-versions" role="group" aria-label="处理同名文件">
          <button :aria-pressed="choice === 'copy'" :disabled="!!pending" @click="choice = 'copy'">
            <span class="lib-radio" /><span
              ><strong>另存一份</strong><small>{{ plan.copy }}</small></span
            >
          </button>
          <button :aria-pressed="choice === 'skip'" :disabled="!!pending" @click="choice = 'skip'">
            <span class="lib-radio" /><span
              ><strong>跳过</strong><small>返回搜索结果，不写入文件</small></span
            >
          </button>
          <button
            v-if="plan.can_replace"
            :aria-pressed="replace"
            :disabled="!!pending"
            @click="choice = 'replace'"
          >
            <span class="lib-radio" /><span
              ><strong>替换已有外挂</strong><small>{{ plan.replace }}</small></span
            >
          </button>
        </div>
        <label v-if="replace" class="cc-ack lib-flex"
          ><input v-model="confirmed" type="checkbox" :disabled="!!pending" />我确认覆盖这个字幕文件</label
        >
      </template>
      <p v-if="!choice" class="lib-hint">请选择同名文件的处理方式。</p>
      <p v-else-if="choice === 'copy'" class="lib-hint">保留已有字幕，视频和内嵌轨道不变。</p>
      <div class="cc-confirm lib-flex">
        <button class="cc-cancel" :disabled="!!pending" @click="back">取消</button>
        <button v-if="checkAgain" class="lib-primary" @click="recheck">重新核对文件</button>
        <button v-else-if="choice === 'skip'" class="lib-primary" :disabled="!!pending" @click="back">
          跳过该文件
        </button>
        <button
          v-else
          class="lib-primary"
          :class="{ 'cc-danger': replace }"
          :disabled="!!pending || !mayWrite(plan, choice, confirmed)"
          @click="save"
        >
          <RefreshCw v-if="pending" class="lib-spinning" /><Replace v-else-if="replace" /><Download v-else />
          {{ pending ? '正在保存…' : replace ? '确认替换' : '确认下载' }}
        </button>
      </div>
    </template>
  </section>
</template>
