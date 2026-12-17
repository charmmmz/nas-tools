<script setup lang="ts">
import InlineReveal from './InlineReveal.vue'
import ProviderMark from './ProviderMark.vue'
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import {
  ArrowUpRight,
  ChevronDown,
  ChevronRight,
  Ellipsis,
  Settings2,
  FolderOpen,
  FileVideo,
  ChevronsUpDown,
  X,
  RefreshCw,
} from '@lucide/vue'
import { allowed, facts, playLink, serverName, subtitle, title } from './api'
import { useLibraryBackdrop } from './artwork'
import { useFilmDetail } from './filmDetail'
import {
  badges,
  canIdentify,
  editionText,
  matches,
  pick,
  seasonList,
  type ShelfItem,
  type Filters,
  type Edition,
  type Choice,
} from './library'
import LibraryStreams from './LibraryStreams.vue'
import FormatMark from './FormatMark.vue'
import Poster from './Poster.vue'
import { showWatchLater } from './watchLater'
import FilmActions from './FilmActions.vue'

const LibrarySubtitles = defineAsyncComponent(() => import('./LibrarySubtitles.vue'))

const props = defineProps<{
  item: ShelfItem
  filters: Filters
  mobile: boolean
  managing: boolean
  busy: boolean
  start?: Choice
  part?: Pick<Choice, 'season' | 'episode'>
  version: number
}>()
const emit = defineEmits<{
  close: []
  subtitles: []
  more: [event: MouseEvent]
  overview: []
  find: [season: number, episode: number]
  subscribe: [season: number]
  guide: []
  change: [choice: Choice | undefined, version: number]
}>()
const files = defineModel<boolean>('files', { required: true })
const tv = props.item.type === 'TV'
const target = props.start || pick(props.item, props.filters)
const season = ref(props.part?.season || target?.season || 1),
  episode = ref(props.part?.episode || target?.episode || 0)
const { film, library, info, currentSub, canFollow, subs } = useFilmDetail(props.item, season)
const actions = ref<InstanceType<typeof FilmActions>>()
const stock = library.data
const catalog = info.data
const seasons = computed(() =>
  Array.from(
    new Set([
      season.value,
      ...seasonList(props.item),
      ...(catalog.value?.seasons || []).map((s) => s.number),
    ]),
  ).sort((a, b) => a - b),
)
const episodes = computed(() =>
  Object.keys(stock.value?.episodes || {})
    .map(Number)
    .sort((a, b) => a - b),
)
const versions = computed<Edition[]>(() =>
  tv ? stock.value?.episodes[episode.value] || [] : stock.value?.versions || [],
)
const index = ref(props.version)
const active = computed(() => versions.value[index.value])
const expanded = ref(false)
const subtitleMode = computed(
  () => !!props.item.item_id && ['jellyfin', 'emby'].includes(stock.value?.server || ''),
)
const targetKey = computed(() => [season.value, episode.value, active.value?.file_key].join(':'))
watch(
  () => props.managing,
  () => (expanded.value = false),
)
const preview = computed(
  () =>
    active.value ||
    (!stock.value && target?.season === (tv ? season.value : 0) && (!tv || target.episode === episode.value)
      ? target
      : undefined),
)
const guide = computed(() => badges(preview.value, true))
const { art, reject } = useLibraryBackdrop(props.item, catalog)
const showPoster = computed(() => !art.value && !info.isLoading.value)
function backdropFailed(event: Event) {
  reject((event.currentTarget as HTMLImageElement).getAttribute('src') || '')
}
const canSearch = allowed('资源搜索') && canIdentify(props.item)
const episodeCount = computed(() => episodes.value.length || props.item.seasons[season.value])
const meta = computed(() =>
  tv
    ? [
        film.value.year,
        '第 ' + season.value + ' 季',
        episodeCount.value ? episodeCount.value + ' 集' : '',
      ].filter(Boolean)
    : facts(film.value).slice(0, 2),
)
const compareSpecs = computed(() => new Set(versions.value.map((v) => editionText(v) || v.codec)).size > 1)
const versionLabel = (v: Edition, i: number) =>
  [v.resolution, v.source].filter(Boolean).join(' ') || '版本 ' + (i + 1)
const fileSummary = computed(() => {
  const v = active.value
  const source = versions.value.length === 1 ? v?.source : ''
  const inferredSource = source && v?.inference_note === '片源'
  return {
    label: [inferredSource ? source + '（推断）' : source, v?.size].filter(Boolean).join(' · '),
    note: inferredSource ? '' : v?.inference_note,
  }
})
function selectVersion(i: number) {
  index.value = i
  expanded.value = false
}
function selectSeason(e: Event) {
  season.value = Number((e.target as HTMLSelectElement).value)
  episode.value = 0
  index.value = -1
  files.value = false
}
function selectEpisode(e: Event) {
  episode.value = Number((e.target as HTMLSelectElement).value)
  index.value = -1
  files.value = false
}
watch(
  episodes,
  (ids) => {
    if (ids.length && !ids.includes(episode.value)) {
      episode.value =
        ids.find((n) => {
          const list = stock.value!.episodes[n]
          return list.some((v) => matches(v, list.length, props.filters))
        }) || ids[0]
    }
  },
  { immediate: true },
)
watch(
  versions,
  (list) => {
    if (!list.length) return
    if (!list[index.value]) {
      index.value = Math.max(
        0,
        list.findIndex((v) => matches(v, list.length, props.filters)),
      )
    }
  },
  { immediate: true },
)
watch(
  [preview, season, episode, index],
  () => {
    const v = preview.value
    emit(
      'change',
      v
        ? {
            ...v,
            season: tv ? season.value : 0,
            episode: tv ? episode.value : 0,
            count: versions.value.length || target?.count || 1,
          }
        : undefined,
      index.value,
    )
  },
  { immediate: true },
)
</script>
<template>
  <section class="lib-detail" aria-label="作品详情">
    <button
      v-if="managing && mobile"
      class="cc-banner"
      aria-label="切换版本或集数"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <span class="cc-mini"><Poster :src="film.image" /></span>
      <span
        ><strong>{{ title(film) }}</strong>
        <small>{{
          tv ? '第 ' + season + ' 季' + (episode ? ' · 第 ' + episode + ' 集' : '') : meta.join(' · ')
        }}</small>
        <small v-if="active">{{ versionLabel(active, index) }} · {{ active.size }}</small> </span
      ><ChevronsUpDown />
    </button>
    <div v-else class="lib-still" :class="{ blurred: showPoster }">
      <img v-if="art" :key="art" class="lib-scenery" :src="art" alt="" @error="backdropFailed" />
      <div v-else-if="showPoster" class="lib-scenery"><Poster :src="film.image" /></div>
      <button
        v-if="!managing && showWatchLater(film)"
        class="lib-icon lib-exit watch-once"
        aria-label="本次待播方式"
        title="本次待播方式"
        aria-haspopup="dialog"
        @click="actions?.openOnce()"
      ><Ellipsis /></button>
      <button
        v-if="!managing"
        class="lib-icon lib-exit"
        :aria-label="mobile ? '更多操作' : '收起详情'"
        @click="mobile ? emit('more', $event) : emit('close')"
      >
        <Settings2 v-if="mobile" /><X v-else />
      </button>
      <button class="lib-title" aria-label="影片详情" @click="emit('overview')">
        <span v-if="showPoster" class="lib-mini"><Poster :src="film.image" /></span>
        <span
          ><em v-if="subtitle(film)">{{ subtitle(film) }}</em
          ><strong>{{ title(film) }}</strong
          ><small>{{ meta.join(' · ') }}</small></span
        >
      </button>
      <button
        class="lib-rail"
        v-if="preview && (guide.length || preview.resolution || preview.effect)"
        @click="emit('guide')"
        aria-label="查看影音规格图例"
      >
        <span v-if="preview.resolution && preview.resolution !== '4K'">{{ preview.resolution }}</span>
        <FormatMark v-if="guide.includes('uhd')" name="uhd" />
        <span v-if="preview.effect === 'sdr'">SDR</span>
        <FormatMark v-for="mark in guide.filter((m) => m !== 'uhd')" :key="mark" :name="mark" />
        <ChevronRight />
      </button>
    </div>
    <div
      v-show="!managing || !mobile || expanded || !active"
      class="lib-inside"
      :class="{ 'lib-single': !tv && !managing && versions.length === 1 }"
    >
      <FilmActions
        v-if="!managing"
        ref="actions"
        :season="tv ? season : undefined"
        :number="tv ? episode : undefined"
        :film="film"
        :can-search="canSearch"
        :can-follow="canFollow && (!!currentSub || canSearch)"
        :subscribed="!!currentSub"
        :subscription-error="!!subs.error.value"
        :episode="tv && !!episode"
        :busy="busy"
        @find="emit('find', tv ? season : 0, tv ? episode : 0)"
        @subscribe="emit('subscribe', tv ? season : 0)"
      />
      <div v-if="tv || versions.length > 1 || !active" class="lib-flex lib-subhead">
        <template v-if="tv">
          <label
            >第 {{ season }} 季<ChevronDown /><select
              aria-label="选择季"
              :value="season"
              @change="selectSeason"
            >
              <option v-for="n in seasons" :key="n" :value="n">第 {{ n }} 季</option>
            </select></label
          >
          <label v-if="episodes.length"
            >第 {{ episode }} 集<ChevronDown /><select
              aria-label="选择集数"
              :value="episode"
              @change="selectEpisode"
            >
              <option v-for="n in episodes" :key="n" :value="n">第 {{ n }} 集</option>
            </select></label
          >
        </template>
        <strong v-else>版本与文件</strong>
        <small v-if="versions.length > 1">{{ versions.length }} 个版本</small>
      </div>
      <div
        v-if="library.isLoading.value"
        class="lib-skeleton lib-checking"
        role="status"
        aria-label="正在核对版本"
      ></div>
      <button
        v-else-if="library.error.value || stock?.complete === false"
        class="lib-hint"
        @click="library.refetch()"
      >
        <RefreshCw />部分规格未能核对，重试
      </button>
      <p v-else-if="!versions.length" class="lib-hint">
        {{ tv ? '本季暂无可核对的分集' : '暂无可核对的文件' }}
      </p>
      <div v-if="active && versions.length > 1" class="lib-versions">
        <button v-for="(v, i) in versions" :key="i" :aria-pressed="i === index" @click="selectVersion(i)">
          <span class="lib-radio"></span>
          <span
            ><strong>{{ versionLabel(v, i) }}</strong
            ><small v-if="compareSpecs && (editionText(v) || v.codec)">{{
              editionText(v) || v.codec
            }}</small></span
          >
          <small>{{ v.size }}</small>
        </button>
      </div>
      <div v-if="managing && active" class="cc-file lib-flex">
        <FileVideo />{{ active.file || '未提供文件名' }}
      </div>
      <template v-if="!managing">
        <button
          v-if="active"
          class="lib-action lib-file-toggle inline-toggle"
          :aria-expanded="files"
          @click="files = !files"
        >
          <FolderOpen />{{ versions.length === 1 ? '版本与文件' : '查看文件'
          }}<small>{{ fileSummary.label }}</small
          ><ChevronDown />
        </button>
        <InlineReveal v-if="active" :open="files">
          <div class="lib-path">
            <strong>{{ active.file || '未提供本地文件名' }}</strong>
            <small v-if="active.video_detail">{{ active.video_detail }}</small>
            <small v-if="allowed('媒体整理') && active.folder">{{ active.folder }}</small>
            <a
              v-if="playLink({ ...film, media_server_url: active.url })"
              :href="active.url"
              target="_blank"
              rel="noopener noreferrer"
              ><ProviderMark :name="serverName(film)" />在 {{ serverName(film) }} 中打开条目<ArrowUpRight
            /></a>
          </div>
        </InlineReveal>
        <LibraryStreams
          v-if="active"
          :key="targetKey + ':' + index"
          :version="active"
          :inference-note="fileSummary.note"
          :can-manage="!!(subtitleMode && active.file_key)"
          @subtitles="emit('subtitles')"
        />
      </template>
    </div>
  </section>
  <LibrarySubtitles
    v-if="managing && active?.file_key && subtitleMode"
    :key="targetKey"
    :film="item"
    :version="active"
    :season="tv ? season : 0"
    :episode="tv ? episode : 0"
  />
  <p v-else-if="managing && !library.isLoading.value" class="lib-hint" role="status">
    请先选择能核对文件的 Jellyfin 或 Emby 版本
  </p>
</template>
