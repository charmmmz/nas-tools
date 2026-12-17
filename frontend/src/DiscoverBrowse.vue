<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useRoute, useRouter } from 'vue-router'
import { ChevronRight, ChevronLeft, Heart, CalendarPlus, ArrowUpRight } from '@lucide/vue'
import { allowed, request, session, title, subtitle, type Film } from './api'
import { calendarEvent, type BrowseResult, type BrowseFilm } from './discoverModel'
import { isVisibleRating } from './providerMarks'
import { useDiscoverySettings } from './discoverySettings'
import Notice from './Notice.vue'
import Poster from './Poster.vue'
import DiscoveryEpisodes from './DiscoveryEpisodes.vue'

const props = defineProps<{ tab: string }>()
const emit = defineEmits<{ details: [film: Film]; select: [film?: Film] }>()
const route = useRoute(),
  router = useRouter()
const { saved, toggle, busy, settings, message, refreshing, error: settingsError, retry } = useDiscoverySettings()
const rank = computed(() => props.tab === 'ranking')
const upcoming = computed(() => props.tab === 'upcoming')
const providers = computed(() => [
  { value: rank.value ? 'week' : 'tmdb', label: 'TMDB' },
  { value: rank.value ? 'top250' : 'douban', label: '豆瓣' },
  ...(session.admin ? [{ value: 'trakt', label: 'Trakt' }] : []),
  ...(rank.value ? [] : [{ value: 'bangumi', label: 'Bangumi' }]),
])
const source = computed(() =>
  upcoming.value
    ? 'upcoming'
    : providers.value.find((s) => s.value === route.query.source)?.value || providers.value[0].value,
)
const showKind = computed(() => ['tmdb', 'douban', 'trakt'].includes(source.value))
const kinds = { all: '全部', MOV: '电影', TV: '剧集' }
const kind = computed(() =>
  showKind.value ? (route.query.kind === 'TV' ? 'TV' : route.query.kind === 'MOV' ? 'MOV' : 'all') : 'MOV',
)
const regions = { US: '美国', CN: '中国大陆', HK: '中国香港', TW: '中国台湾', JP: '日本', GB: '英国' }
const region = computed(() => String(route.query.region || 'US'))
const days = computed(() =>
  ['7', '14', '30', '45', '60', '90'].includes(String(route.query.days)) ? String(route.query.days) : '45',
)
const weekday = computed(() => String(route.query.weekday || '0'))
const page = computed(() => Math.max(1, Math.min(Number(route.query.page) || 1, 500)))
function filter(key: string, value: string) {
  router.replace({
    path: '/discover',
    query: {
      ...route.query,
      page: undefined,
      ...(key === 'source' ? { kind: undefined, weekday: undefined } : {}),
      [key]: value,
    },
  })
}
function next(n: number) {
  router.push({ path: '/discover', query: { ...route.query, page: String(n) } })
}
const params = computed(() =>
  new URLSearchParams({
    source: source.value,
    kind: kind.value,
    page: String(page.value),
    ...(upcoming.value ? { region: region.value, days: days.value } : {}),
    ...(source.value === 'bangumi' ? { weekday: weekday.value } : {}),
  }).toString(),
)
const { data, error, isFetching, refetch } = useQuery({
  queryKey: computed(() => ['discover-browse', params.value] as const),
  queryFn: ({ signal, queryKey }) => request<BrowseResult>('discover/browse?' + queryKey[1], signal),
  staleTime: 5 * 60 * 1000,
})
const selected = ref('')
const downloaded = ref(new Set<string>())
watch(
  data,
  (v) => {
    selected.value = ''
    emit('select', v?.items[0])
  },
  { immediate: true },
)
function open(item: BrowseFilm) {
  selected.value = item.event_id || item.key
  emit('select', item)
  emit('details', item)
}
function remind(item: BrowseFilm) {
  const event = calendarEvent(item)
  if (!event) return
  const href = URL.createObjectURL(new Blob([event], { type: 'text/calendar;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = href
  link.download = 'Row9-' + item.event_date + '-' + item.tmdbid + '.ics'
  link.click()
  downloaded.value.add(item.event_id || item.key)
  setTimeout(() => URL.revokeObjectURL(href), 60000)
}
</script>
<template>
  <section class="discover-browse">
    <div class="db-filters">
      <template v-if="upcoming">
        <h2>上映日历</h2>
        <div class="db-chips">
          <select
            aria-label="上映地区"
            :value="region"
            @change="filter('region', ($event.target as HTMLSelectElement).value)"
          >
            <option v-for="(label, value) of regions" :key="value" :value="value">{{ label }}</option>
          </select>
          <select
            aria-label="未来天数"
            :value="days"
            @change="filter('days', ($event.target as HTMLSelectElement).value)"
          >
            <option v-for="n in [7, 14, 30, 45, 60, 90]" :key="n" :value="String(n)">未来 {{ n }} 天</option>
          </select>
        </div>
      </template>
      <template v-else>
        <div class="db-chips" role="group" aria-label="来源">
          <button
            v-for="provider of providers"
            :key="provider.value"
            :aria-pressed="provider.value === source"
            @click="filter('source', provider.value)"
          >
            {{ provider.label }}
          </button>
        </div>
        <div class="db-chips" v-if="showKind" role="group" aria-label="影视类型">
          <button
            v-for="(name, value) of kinds"
            :key="value"
            :aria-pressed="kind === value"
            @click="filter('kind', value)"
          >
            {{ name }}
          </button>
        </div>
        <select
          v-else-if="source === 'bangumi'"
          aria-label="放送日"
          :value="weekday"
          @change="filter('weekday', ($event.target as HTMLSelectElement).value)"
        >
          <option
            v-for="(day, index) of ['全部放送日', '周一', '周二', '周三', '周四', '周五', '周六', '周日']"
            :key="index"
            :value="index"
          >
            {{ day }}
          </option>
        </select>
      </template>
    </div>
    <div v-if="data?.label || upcoming" class="db-filters">
      <small>
        {{ data?.label }}
        <template v-if="upcoming">{{ data?.label ? ' · ' : '' }}可导入日历，提前一天提醒</template>
      </small>
      <RouterLink v-if="upcoming && allowed('订阅管理')" class="link" to="/following"
        >剧集日程 <ChevronRight
      /></RouterLink>
    </div>
    <p v-if="settings?.favorites_error || settingsError" class="error" role="alert">
      {{ settings?.favorites_error || '未能读取收藏' }} <button class="link" @click="retry()">重试</button>
    </p>
    <p v-if="message" class="error" role="alert">{{ message }}</p>
    <Notice
      v-if="!data?.items?.length"
      :busy="isFetching"
      :loading-label="upcoming ? '正在获取上映日程' : '正在获取片单'"
      :error="error"
      :empty="
        source === 'trakt'
          ? '暂无推荐，请核对 Trakt 授权。'
          : upcoming
            ? '该地区和时间内暂无排期'
            : '这一页还没有内容'
      "
      @retry="refetch()"
    />
    <div
      v-for="(item, n) of data?.items"
      :key="item.event_id || item.key"
      class="db-entry"
      :class="{ selected: selected === (item.event_id || item.key) }"
    >
      <button class="db-item" @click="open(item)">
        <em v-if="rank" :class="{ top: page === 1 && n < 3 }">{{ (data?.offset || 0) + n + 1 }}</em>
        <time v-if="upcoming" :datetime="item.event_date"
          >{{ Number(item.event_date?.slice(5, 7)) }} 月<strong>{{ item.event_date?.slice(8) }}</strong></time
        >
        <Poster v-if="source !== 'bangumi'" :src="item.image" />
        <span class="db-name"
          ><strong>{{ title(item) }}</strong>
          <small>{{
            [
              item.event_type_name || item.weekday || subtitle(item),
              item.year,
              item.type === 'TV' ? '剧集' : '电影',
              item.local ? '已入库' : '',
            ]
              .filter(Boolean)
              .join(' · ')
          }}</small>
        </span>
        <b v-if="isVisibleRating(item.rating) && !upcoming">{{ item.rating.display }}</b>
        <ChevronRight v-if="!upcoming" />
      </button>
      <a
        v-if="item.key.startsWith('TV:BG:')"
        class="small"
        :href="'https://bgm.tv/subject/' + item.key.slice(6)"
        target="_blank"
        rel="noopener noreferrer"
        aria-label="在 Bangumi 打开"
        ><ArrowUpRight
      /></a>
      <button
        v-if="upcoming"
        class="db-calendar"
        :title="'下载 ' + title(item) + ' 的日历提醒'"
        @click="remind(item)"
      >
        <CalendarPlus />{{ downloaded.has(item.event_id || item.key) ? '已导出' : '提醒我' }}
      </button>
      <button
        v-else
        class="small db-heart"
        :aria-pressed="saved(item)"
        :aria-label="(saved(item) ? '取消收藏' : '收藏') + title(item)"
        :disabled="busy || refreshing || !settings || !!settings.favorites_error || !!settingsError"
        @click="toggle(item)"
      >
        <Heart />
      </button>
    </div>
    <div class="pager" v-if="page > 1 || data?.more">
      <button class="small" aria-label="上一页" :disabled="page <= 1" @click="next(page - 1)">
        <ChevronLeft />
      </button>
      第 {{ page }} 页
      <button class="small" aria-label="下一页" :disabled="!data?.more" @click="next(page + 1)">
        <ChevronRight />
      </button>
    </div>
    <DiscoveryEpisodes
      v-if="upcoming && allowed('订阅管理') && page === 1"
      :days="Number(days)"
      @details="open"
    />
  </section>
</template>
<style scoped>
.db-filters,
.db-entry,
.db-item {
  display: flex;
  align-items: center;
  gap: 14px;
}
.db-filters {
  justify-content: space-between;
  flex-wrap: wrap;
  margin: 16px 0;
}
.db-filters h2 {
  font-size: 25px;
}
.db-filters select {
  background: var(--wash);
  border: 0;
  color: var(--ink);
  padding: 9px 14px;
  font: inherit;
  font-size: 14px;
  border-radius: 24px;
  max-width: 100%;
}
.db-entry {
  border-bottom: 1px solid var(--line);
  gap: 9px;
}
.db-item {
  flex: 1;
  min-width: 0;
  justify-content: flex-start;
  text-align: left;
  padding: 13px 0;
}
.db-item em,
.db-item time {
  color: var(--quiet);
  flex: none;
  text-align: center;
  width: 45px;
}
.db-item em {
  font-size: 25px;
}
.db-item em.top,
.db-item:hover,
.db-entry.selected .db-name strong {
  color: var(--signal);
}
.db-item time {
  font-size: 13px;
}
.db-item time strong {
  font: 25px/1.2 var(--latin);
  display: block;
  color: var(--ink);
}
.db-item :is(img, .placeholder) {
  width: 44px;
  height: 66px;
  flex: none;
  border-radius: 6px;
}
.db-item b {
  font-size: 14px;
  font-weight: 570;
  font-variant-numeric: tabular-nums;
}
.db-name {
  flex: 1;
  min-width: 0;
}
.db-name strong,
.db-name small {
  display: block;
  overflow-wrap: anywhere;
}
.db-name small {
  margin-top: 3px;
}
.db-calendar {
  border-radius: 30px;
  background: var(--wash);
  padding: 9px 15px;
  font-size: 13px;
}
.db-heart[aria-pressed='true'] svg {
  fill: var(--signal);
  stroke: var(--signal);
}
.db-filters .link {
  font-size: 13px;
}
@media (max-width: 560px) {
  .db-entry,
  .db-item {
    gap: 8px;
    font-size: 14px;
  }
  .db-item em,
  .db-item time {
    width: 32px;
  }
  .db-item :is(img, .placeholder) {
    width: 38px;
    height: 57px;
  }
  .db-name small {
    font-size: 12px;
  }
  .db-filters select {
    font-size: 16px;
    padding-inline: 6px;
    min-height: 44px;
  }
  .db-calendar {
    padding: 11px;
    min-height: 44px;
  }
  .db-item > svg {
    display: none;
  }
  .db-calendar svg {
    display: none;
  }
}
</style>
