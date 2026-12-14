<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { useInfiniteQuery, useQueryClient } from '@tanstack/vue-query'
import { useRoute, useRouter } from 'vue-router'
import {
  CheckCheck,
  BookmarkCheck,
  ChevronRight,
  ChevronLeft,
  ListChecks,
  Search,
  X,
  Undo2,
  Inbox as InboxIcon,
} from '@lucide/vue'
import { allowed, request, type Film } from './api'
import { day, time, task, tabs, status, toolsLink, type Activity, type Inbox, type Tab } from './activity'
import ActivityDetail from './ActivityDetail.vue'
import ActivityTools from './ActivityTools.vue'
import Poster from './Poster.vue'
import Notice from './Notice.vue'
import DownloadRing from './DownloadRing.vue'

defineEmits<{details:[film:Film]}>()
const route = useRoute()
const router = useRouter()
const cache = useQueryClient()
const canManage = allowed('下载管理') || allowed('媒体整理')
const tools = computed(() => route.query.tools === '1' && canManage)
const filter = ref<Tab>('all')
const query = ref('')
const search = ref('')
const input = ref<HTMLInputElement>()
const finding = ref(false)
const selected = ref<Activity>()
const undo = ref('')
const message = ref('')
const marking = ref(false)
const phoneDetail = computed(() => !!route.query.task)
const searchKey = computed(() => ['activity', filter.value, search.value] as const)
const results = useInfiniteQuery({
  queryKey: searchKey,
  initialPageParam: 0,
  enabled: computed(() => !tools.value),
  queryFn: ({ signal, pageParam, queryKey }) => {
    const params = new URLSearchParams({ tab: queryKey[1], q: queryKey[2] })
    if (pageParam) params.set('before', String(pageParam))
    return request<Inbox>('activity?' + params, signal)
  },
  getNextPageParam: (page) => (page.more ? page.items.at(-1)?.revision : undefined),
  refetchInterval: 12000,
  refetchOnWindowFocus: true,
  staleTime: 0,
})
const summary = computed(() => results.data.value?.pages[0])
watch(summary, (data) => {
  if (data) cache.setQueryData(['activityCount'], { unread: data.unread })
})
const rows = computed(() => {
  const list = results.data.value?.pages.flatMap((p) => p.items) || []
  const seen = new Set<number>()
  return list.filter((row) => !seen.has(row.id) && seen.add(row.id))
})
const current = computed(() => {
  const target = Number(route.query.task) || selected.value?.id
  return (
    rows.value.find((row) => row.id === target) ||
    (selected.value?.id === target ? selected.value : undefined) ||
    rows.value[0]
  )
})
const groups = computed(() => {
  const output = new Map<string, Activity[]>()
  for (const item of rows.value) {
    const key = day(item.events[0].time)
    if (!output.has(key)) output.set(key, [])
    output.get(key)!.push(item)
  }
  return output
})
let timer: number
watch(query, (value) => {
  clearTimeout(timer)
  timer = window.setTimeout(() => {
    search.value = value.trim()
  }, 230)
})
onUnmounted(() => clearTimeout(timer))
watch([filter, search], () => {
  selected.value = undefined
  message.value = ''
})
watch(
  () => route.query.task,
  async (id) => {
    if (!id) return
    const target = Number(id)
    if (selected.value?.id === target) return
    const data = await request<Inbox>('activity?item=' + target).catch(() => null)
    if (Number(route.query.task) !== target) return
    if (data?.items[0]) selected.value = data.items[0]
    else back()
  },
  { immediate: true },
)
function back() {
  if (window.history.state?.back?.startsWith('/activity')) router.back()
  else router.replace('/activity')
}
function resetFilters() {
  filter.value = 'all'
  query.value = ''
}
function toggleSearch() {
  finding.value = !finding.value
  if (finding.value) nextTick(() => input.value?.focus())
  else query.value = ''
}
async function refresh() {
  await cache.invalidateQueries({ queryKey: ['activity'] })
  await cache.invalidateQueries({ queryKey: ['activityCount'] })
}
async function mark(operation: string, item?: Activity) {
  if (marking.value) return
  marking.value = true
  message.value = ''
  try {
    const result = await request<{ batch?: string }>('activity/read', undefined, {
      operation,
      id: item?.id,
      revision: item?.revision ?? summary.value?.revision,
      batch: undo.value,
    })
    undo.value = result.batch || ''
    if (item && selected.value?.id === item.id) selected.value = { ...item, unread: operation === 'unread' }
    if (!item && filter.value === 'unread') selected.value = undefined
    await refresh()
  } catch (e) {
    message.value = (e as Error).message
    await results.refetch()
  } finally {
    marking.value = false
  }
}
async function acted(item: Activity) {
  const response = await request<Inbox>('activity?item=' + item.id)
  if (response.items[0] && current.value?.id === item.id) selected.value = response.items[0]
  await refresh()
}
function select(item: Activity) {
  selected.value = item
  message.value = ''
  if (item.unread) void mark('read', item)
  if (matchMedia('(max-width:800px)').matches) router.push({ path: '/activity', query: { task: item.id } })
}
function move(e: KeyboardEvent, item: Activity) {
  const target = rows.value[rows.value.indexOf(item) + (e.key === 'ArrowDown' ? 1 : -1)]
  if (!target) return
  document.querySelector<HTMLButtonElement>('[data-entry="' + target.id + '"]')?.focus()
  if (!matchMedia('(max-width:800px)').matches) select(target)
}
</script>
<template>
  <div class="activity-page" @keydown.esc="phoneDetail ? back() : finding && toggleSearch()">
    <template v-if="tools">
      <RouterLink class="link" to="/activity"><ChevronLeft />返回动态</RouterLink>
      <ActivityTools />
    </template>
    <div v-else class="feed" :class="{ 'on-detail': phoneDetail && current }">
      <section class="entries" aria-label="我的动态">
        <div class="heading">
          <h1>动态</h1>
          <button
            class="mark-all"
            :disabled="marking || !(summary?.unread || undo)"
            @click="mark(undo ? 'undo' : 'all')"
          >
            <Undo2 v-if="undo" /><CheckCheck v-else />{{ undo ? '撤销已读' : '全部已读' }}
          </button>
          <button class="tool" aria-label="搜索动态" title="搜索动态" @click="toggleSearch">
            <Search />
          </button>
          <RouterLink
            v-if="canManage"
            :to="toolsLink"
            class="tool"
            aria-label="任务与文件"
            title="下载队列、手动识别与整理记录"
            ><ListChecks
          /></RouterLink>
        </div>
        <div v-if="finding" class="find-row">
          <Search /><input
            ref="input"
            v-model="query"
            type="text"
            maxlength="120"
            placeholder="片名、年份、集数或画质"
            aria-label="筛选动态"
          />
          <button class="tool" @click="toggleSearch" aria-label="关闭搜索"><X /></button>
        </div>
        <div class="filters" role="group" aria-label="动态筛选">
          <button
            v-for="(label, key) in tabs"
            :key="key"
            :aria-pressed="filter === key"
            @click="filter = key"
          >
            {{ label }}<small v-if="key === 'unread' && summary?.unread">{{ summary.unread }}</small>
            <small v-if="key === 'issues' && summary?.issues">{{ summary.issues }}</small>
          </button>
        </div>
        <Notice
          v-if="results.isPending.value || results.error.value"
          :busy="results.isFetching.value"
          :error="results.error.value"
          @retry="results.refetch()"
        />
        <div v-else-if="!rows.length" class="blank">
          <InboxIcon />
          {{
            search
              ? '没有匹配的动态'
              : filter === 'all'
                ? '还没有新动态'
                : filter === 'unread'
                  ? '没有未读动态'
                  : filter === 'active'
                    ? '没有进行中的任务'
                    : '没有待处理的任务'
          }}
          <button v-if="search || filter !== 'all'" class="link" @click="resetFilters">查看全部动态</button>
          <RouterLink v-else-if="canManage" :to="toolsLink" class="link"
            >任务与文件 <ChevronRight
          /></RouterLink>
        </div>
        <section v-for="[date, items] in groups" :key="date" class="group">
          <h3>{{ date }}</h3>
          <button
            v-for="item in items"
            :key="item.id"
            :data-entry="item.id"
            class="entry-row"
            :class="{ unread: item.unread, chosen: current?.id === item.id }"
            :aria-pressed="current?.id === item.id"
            @click="select(item)"
            @keydown.up.prevent="move($event, item)"
            @keydown.down.prevent="move($event, item)"
          >
            <span class="dot" v-if="item.unread" role="img" aria-label="未读"></span>
            <Poster :src="item.image" />
            <span class="copy">
              <span class="name"
                ><strong>{{ item.title }}</strong
                ><small>{{ item.episode || item.year }}</small>
                <BookmarkCheck
                  v-if="
                    item.subscription && ['submitted', 'paused', 'queued', 'running'].includes(item.state)
                  "
                  class="by-subscription"
                  role="img"
                  aria-label="订阅命中"
              /></span>
              <span class="event" :class="status[item.state][2]">
                <DownloadRing v-if="item.state === 'running' && item.live" :task="task(item)" />
                <component v-else :is="status[item.state][1]" />
                <span>{{ status[item.state][0] }}</span>
                <small v-if="item.state === 'conflict'">· 文件重名</small>
                <small v-else-if="item.state === 'awaiting'">· 等待开始</small>
                <small v-else-if="item.resolution">· {{ item.resolution }}</small>
              </span>
            </span>
            <time>{{ time(item.events[0].time) }}</time
            ><ChevronRight class="next" />
          </button>
        </section>
        <button
          v-if="results.hasNextPage.value"
          class="link"
          :disabled="results.isFetching.value"
          @click="results.fetchNextPage()"
        >
          更早的动态
        </button>
      </section>
      <ActivityDetail
        v-if="current"
        :key="current.id"
        :item="current"
        :marking="marking"
        :refresh="acted"
        @details="$emit('details',$event)"
        @back="back"
        @mark="mark($event, current)"
      />
      <p v-if="message" class="error" role="alert">{{ message }}</p>
    </div>
  </div>
</template>
<style scoped>
.activity-page {
  min-height: 68vh;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
  --muted: color-mix(in srgb, var(--ink) 72%, var(--paper));
  --blue: light-dark(#286596, #94c5ee);
  --green: light-dark(#257451, #8fcea7);
  --issue: light-dark(#ad3731, #ff8d83);
}
.feed {
  display: grid;
  grid-template-columns: minmax(0, 43fr) minmax(0, 57fr);
  align-items: start;
  gap: clamp(32px, 5vw, 85px);
}
.heading,
.filters,
.find-row,
.name,
.event,
.blank {
  display: flex;
  align-items: center;
}
.heading {
  gap: 3px;
}
.heading h1 {
  font-size: clamp(32px, 3vw, 46px);
  margin-right: auto;
}
.heading .mark-all,
.tool {
  font-size: 13px;
  min-height: 40px;
  color: var(--quiet);
  gap: 5px;
  white-space: nowrap;
}
.by-subscription {
  color: var(--signal);
  width: 15px;
  height: 15px;
}
.tool {
  width: 36px;
  border-radius: 50%;
}
.tool:hover,
.mark-all:hover {
  color: var(--signal);
}
.find-row {
  border: 1px solid var(--line);
  border-radius: 10px;
  padding-left: 12px;
  color: var(--quiet);
  gap: 10px;
  margin-top: 10px;
}
.find-row input {
  flex: 1;
  font-size: 16px;
  min-height: 42px;
  outline: none;
  color: var(--ink);
}
.find-row:focus-within {
  border-color: var(--signal);
}
.filters {
  height: 52px;
  gap: clamp(18px, 2.75vw, 32px);
  border-bottom: 1px solid var(--line);
  margin-top: 5px;
}
.filters button {
  height: 100%;
  position: relative;
  gap: 5px;
  color: var(--quiet);
  font-size: 14px;
}
.filters button[aria-pressed='true'],
.filters button:hover {
  color: var(--ink);
}
.filters [aria-pressed='true']:after {
  content: '';
  position: absolute;
  inset: auto 0 -1px;
  height: 2px;
  background: var(--red);
}
.filters small {
  color: var(--signal);
  font-size: 12px;
  font-weight: 550;
}
.group h3 {
  font:
    500 12px/18px 'Helvetica Neue',
    Arial,
    sans-serif;
  letter-spacing: normal;
  color: var(--quiet);
  margin: 17px 0 7px;
}
.group + .group {
  border-top: 1px solid var(--line);
  margin-top: 13px;
}
.entry-row {
  display: grid;
  grid-template-columns: clamp(36px, 3vw, 46px) minmax(0, 1fr) auto;
  align-items: center;
  position: relative;
  gap: 13px;
  text-align: left;
  padding: 10px 14px;
  margin: 1px -14px;
  width: calc(100% + 28px);
  border-radius: 11px;
}
.entry-row:deep(img),
.entry-row:deep(.placeholder) {
  width: 100%;
  height: auto;
  aspect-ratio: 2/3;
  border-radius: 5px;
}
.entry-row:hover {
  background: var(--wash);
}
.entry-row.chosen {
  background: var(--warm);
}
.dot {
  position: absolute;
  left: 1px;
  width: 6px;
  height: 6px;
  background: var(--red);
  border-radius: 50%;
}
.name,
.event {
  flex-wrap: wrap;
  gap: 0 7px;
  line-height: 1.5;
}
.name {
  font-size: clamp(15px, 1.1vw, 18px);
}
.event {
  font-size: 13px;
  color: var(--muted);
  margin-top: 4px;
  gap: 0 6px;
}
.event svg {
  width: 15px;
  height: 15px;
}
.green svg {
  color: var(--green);
}
.saved svg {
  color: var(--signal);
}
.blue svg {
  color: var(--blue);
}
.issue {
  color: var(--issue);
}
.next {
  display: none;
}
.entry-row time,
.entry-row small {
  font-size: 12px;
  color: var(--quiet);
}
.entry-row time {
  align-self: start;
  margin-top: 6px;
}
.blank {
  flex-direction: column;
  justify-content: center;
  gap: 12px;
  color: var(--quiet);
  min-height: 245px;
}
.blank svg {
  width: 26px;
  height: 26px;
}
.blank .link svg {
  width: 16px;
  height: 16px;
}
.error {
  grid-column: 1/-1;
}
@media (max-width: 800px) {
  .activity-page {
    min-height: calc(100svh - 83px);
  }
  .feed {
    display: block;
    padding-inline: 14px;
    margin-inline: -14px;
  }
  .entries {
    max-width: 540px;
    margin: auto;
  }
  .on-detail .entries,
  .feed:not(.on-detail) :deep(.detail) {
    display: none;
  }
  .entry-row.chosen {
    background: transparent;
  }
  .entry-row {
    grid-template-columns: 36px minmax(0, 1fr) auto 14px;
    gap: 10px;
    padding-right: 9px;
  }
  .entry-row time {
    align-self: center;
    margin-top: 0;
  }
  .next {
    display: block;
    color: var(--quiet);
    width: 14px;
  }
  .filters {
    gap: clamp(14px, 5.9vw, 26px);
  }
  .heading h1 {
    font-size: 30px;
  }
  .tool,
  .mark-all {
    min-height: 44px;
    width: auto;
    min-width: 44px;
  }
  .filters button,
  .event {
    font-size: 13px;
  }
}
@media (max-width: 355px) {
  .entry-row {
    gap: 7px;
  }
  .name {
    font-size: 14px;
  }
  .entry-row small,
  .entry-row time {
    font-size: 11.5px;
  }
  .event {
    font-size: 12px;
  }
}
</style>
