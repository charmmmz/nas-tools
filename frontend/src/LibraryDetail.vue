<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  ArrowUpRight,
  BookmarkPlus,
  BookmarkCheck,
  Captions,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  Ellipsis,
  FolderOpen,
  Search,
  ScanLine,
  AudioLines,
  X,
  RefreshCw,
} from '@lucide/vue'
import { allowed, backdrop, facts, playLink, serverName, subtitle, title } from './api'
import { useFilmDetail } from './filmDetail'
import {
  badges,
  canIdentify,
  editionText,
  markName,
  matches,
  pick,
  seasonList,
  type ShelfItem,
  type Filters,
  type Edition,
  type Choice,
} from './library'
import FormatMark from './FormatMark.vue'
import Poster from './Poster.vue'

const props = defineProps<{
  item: ShelfItem
  filters: Filters
  mobile: boolean
  busy: boolean
  start?: Choice
  part?: Pick<Choice, 'season' | 'episode'>
  version: number
}>()
const emit = defineEmits<{
  close: []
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
const preview = computed(
  () =>
    active.value ||
    (!stock.value && target?.season === (tv ? season.value : 0) && (!tv || target.episode === episode.value)
      ? target
      : undefined),
)
const guide = computed(() => badges(preview.value, true))
const noBackdrop = ref(false)
const art = computed(() => (noBackdrop.value ? '' : backdrop(film.value)))
const audioOpen = ref(false),
  subtitleOpen = ref(false)
const audio = computed(() => active.value?.audio || [])
const languages: Record<string, string> = {
  en: '英语',
  eng: '英语',
  zh: '中文',
  chi: '中文',
  zho: '中文',
  jpn: '日语',
  ja: '日语',
  kor: '韩语',
  ko: '韩语',
  fra: '法语',
  fre: '法语',
  yue: '粤语',
}
const language = computed(() => languages[active.value?.languages?.[0] || ''])
const subsList = computed(() => active.value?.subtitles)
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
const carriers = computed(() => active.value?.carrier || active.value?.sound)
const trackLabel = computed(() =>
  audio.value.length > 1
    ? audio.value.length + ' 条音轨'
    : audio.value[0] || markName(carriers.value) || '暂无信息',
)
const subLabel = computed(() =>
  subsList.value?.length
    ? subsList.value.length > 2
      ? subsList.value.length + ' 条字幕'
      : subsList.value.map((s) => s.label).join(' · ')
    : subsList.value
      ? '未发现字幕'
      : '暂无信息',
)
const versionLabel = (v: Edition, i: number) =>
  [v.resolution, v.source].filter(Boolean).join(' ') || '版本 ' + (i + 1)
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
    audioOpen.value = subtitleOpen.value = false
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
    <div class="lib-still" :class="{ blurred: !art }">
      <img v-if="art" class="lib-scenery" :src="art" alt="" @error="noBackdrop = true" />
      <div v-else class="lib-scenery"><Poster :src="film.image" /></div>
      <button
        class="lib-icon lib-exit"
        :aria-label="mobile ? '更多操作' : '收起详情'"
        @click="mobile ? emit('more', $event) : emit('close')"
      >
        <Ellipsis v-if="mobile" /><X v-else />
      </button>
      <button class="lib-title" aria-label="影片详情" @click="emit('overview')">
        <span v-if="!art" class="lib-mini"><Poster :src="film.image" /></span>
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
    <div class="lib-inside">
      <div class="lib-flex lib-subhead">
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
        <small v-if="versions.length">{{ versions.length }} 个版本</small>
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
      <div v-if="active" class="lib-versions">
        <button v-for="(v, i) in versions" :key="i" :aria-pressed="i === index" @click="index = i">
          <span class="lib-radio"></span>
          <span
            ><strong>{{ versionLabel(v, i) }}</strong
            ><small v-if="editionText(v) || v.codec">{{ editionText(v) || v.codec }}</small></span
          >
          <small>{{ v.size }}</small>
        </button>
      </div>
      <div v-if="active" class="lib-info" :key="episode + ':' + index" aria-live="polite">
        <div class="lib-row">
          <ScanLine />视频<span>{{
            [active.codec, active.resolution === '4K' ? '2160p' : active.resolution]
              .filter(Boolean)
              .join(' · ') || '暂无信息'
          }}</span>
        </div>
        <button
          class="lib-row"
          :disabled="!audio.length"
          :aria-expanded="audioOpen"
          @click="audioOpen = !audioOpen"
        >
          <AudioLines />音轨
          <span v-if="carriers" class="lib-track"
            ><small v-if="audio.length > 1">{{ audio.length }} 条</small
            ><small v-else-if="language">{{ language }}</small
            ><FormatMark :name="carriers"
          /></span>
          <span v-else>{{ trackLabel }}</span
          ><ChevronDown v-if="audio.length" />
        </button>
        <div v-if="audioOpen" class="lib-track-list">
          <span v-for="(track, i) in audio" :key="i">{{ track }}</span>
        </div>
        <button
          class="lib-row"
          :disabled="!subsList?.length"
          :aria-expanded="subtitleOpen"
          @click="subtitleOpen = !subtitleOpen"
        >
          <Captions />字幕<span>{{ subLabel }}</span
          ><ChevronDown v-if="subsList?.length" />
        </button>
        <div v-if="subtitleOpen" class="lib-track-list">
          <span v-for="(sub, i) in subsList" :key="i"
            >{{ sub.label }} · {{ sub.external ? '外挂' : '内嵌' }}</span
          >
        </div>
      </div>
      <button v-if="active" class="lib-action" :aria-expanded="files" @click="files = !files">
        <FolderOpen />{{ files ? '收起文件' : '查看文件' }}<small>{{ active.size }}</small
        ><ChevronUp v-if="files" /><ChevronDown v-else />
      </button>
      <div v-if="files && active" class="lib-path">
        <strong>{{ active.file || '未提供本地文件名' }}</strong>
        <small v-if="allowed('媒体整理') && active.folder">{{ active.folder }}</small>
        <a
          v-if="playLink({ ...film, media_server_url: active.url })"
          :href="active.url"
          target="_blank"
          rel="noopener noreferrer"
          >在 {{ serverName(film) }} 中打开条目<ArrowUpRight
        /></a>
      </div>
      <button
        v-if="canFollow && (currentSub || canSearch)"
        class="lib-action"
        @click="emit('subscribe', tv ? season : 0)"
      >
        <BookmarkCheck v-if="currentSub" /><BookmarkPlus v-else />{{
          currentSub ? '订阅条件' : tv ? '订阅本季' : '订阅'
        }}<small>{{ currentSub ? '已订阅' : subs.error.value ? '待核对' : '' }}</small
        ><ChevronRight />
      </button>
      <button
        v-if="canSearch"
        :disabled="busy"
        class="lib-primary lib-find"
        @click="emit('find', tv ? season : 0, tv ? episode : 0)"
      >
        <Search />{{ busy ? '正在搜索…' : tv && episode ? '查找本集' : '找资源' }}
      </button>
    </div>
  </section>
</template>
