<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted, shallowReactive } from 'vue'
import { ArrowUpRight, CircleHelp, ArrowDownToLine, Pause, Play } from '@lucide/vue'
import { allowed, classic, request, progress, type Feed, type Download } from './api'
import { useUnknown } from './data'
import { useDownloadDisplay } from './downloadDisplay'
import Poster from './Poster.vue'
import Notice from './Notice.vue'
import FileReview from './FileReview.vue'
import RecentTransfers from './RecentTransfers.vue'

const unknown = useUnknown()
const files = computed(() => unknown.data.value?.items || [])
type Tab = 'review' | 'downloads' | 'history'
const chosenTab = ref<Tab>()
const titles = { review: '手动识别', downloads: '下载进度', history: '最近 20 条整理记录' }
const tab = computed({
  get: () =>
    chosenTab.value ??
    (allowed('媒体整理') &&
    (files.value.length || unknown.isPending.value || unknown.error.value || !allowed('下载管理'))
      ? 'review'
      : 'downloads'),
  set: (value: Tab) => (chosenTab.value = value),
})
const selected = ref<number>()
const file = computed(() => files.value.find((x) => x.id === selected.value) ?? files.value[0])
const tasks = shallowReactive(new Map<string, Download>())
const { vDisplay, details } = useDownloadDisplay(tasks)
const limit = ref(30)
const query = ref('')
const matches = computed(() =>
  Array.from(tasks.values()).filter((x) =>
    [x.name || x.id, details.get(x.id)?.title]
      .join(' ')
      .toLowerCase()
      .includes(query.value.trim().toLowerCase()),
  ),
)
const states: Record<string, string> = { Downloading: '下载中', Queued: '排队', Stoped: '已暂停' }
const failure = ref<Error | null>(null)
const waiting = ref(true)
const controlError = ref('')
const submitted = shallowReactive(new Map<string, { state: string; time: number }>())
let cursor = ''
let timer: number
let controller: AbortController | undefined
function stop() {
  controller?.abort()
  clearTimeout(timer)
}
async function refresh() {
  stop()
  if (!allowed('下载管理') || tab.value !== 'downloads' || document.hidden) return
  const { signal } = (controller = new AbortController())
  try {
    const feed = await request<Feed>('downloads?cursor=' + encodeURIComponent(cursor), signal)
    if (signal.aborted) return
    if (feed.reset) tasks.clear()
    for (const id of feed.removed) tasks.delete(id)
    for (const task of feed.changed) tasks.set(task.id, task)
    for (const [id, detail] of details) if (tasks.get(id)?.name !== detail.name) details.delete(id)
    for (const [id, status] of submitted) {
      const row = tasks.get(id)
      if (!row || row.state !== status.state) submitted.delete(id)
      else if (Date.now() - status.time > 12000) {
        controlError.value = '下载器尚未确认状态，请稍后重试'
        submitted.delete(id)
      }
    }
    cursor = feed.cursor
    failure.value = null
  } catch (e) {
    if (!signal.aborted) failure.value = e as Error
  } finally {
    if (!signal.aborted) {
      waiting.value = false
      timer = window.setTimeout(refresh, failure.value ? 5000 : 2000)
    }
  }
}
async function control(task: Download) {
  if (submitted.has(task.id)) return
  controlError.value = ''
  submitted.set(task.id, { state: task.state, time: Date.now() })
  try {
    await request('downloads/control', undefined, {
      id: task.id,
      name: task.name,
      operation: task.state === 'Stoped' ? 'resume' : 'pause',
    })
  } catch (e) {
    submitted.delete(task.id)
    controlError.value = (e as Error).message
  }
}
function selectFile(id: number) {
  selected.value = id
  if (matchMedia('(max-width:800px)').matches) {
    document.querySelector('.check-file')?.scrollIntoView({ block: 'center' })
  }
}
let sent: number | undefined
function handoff() {
  sent = file.value?.id
  chosenTab.value = 'review'
}
async function returnToReview() {
  if (sent == null || document.hidden) return
  const previous = sent
  sent = undefined
  const index = files.value.findIndex((item) => item.id === previous)
  const result = await unknown.refetch()
  if (index >= 0 && !result.error && !files.value.some((item) => item.id === previous))
    selected.value = files.value[Math.min(index, files.value.length - 1)]?.id
}
watch(tab, () => {
  if (tab.value === 'review') unknown.refetch()
  refresh()
})
watch(query, () => (limit.value = 30))
onMounted(() => {
  refresh()
  document.addEventListener('visibilitychange', refresh)
  window.addEventListener('focus', returnToReview)
  document.addEventListener('visibilitychange', returnToReview)
})
onUnmounted(() => {
  stop()
  document.removeEventListener('visibilitychange', refresh)
  window.removeEventListener('focus', returnToReview)
  document.removeEventListener('visibilitychange', returnToReview)
})
</script>
<template>
  <section class="inner">
    <div class="kicker">任务与文件<span></span> {{ titles[tab] }}</div>
    <h1>动态</h1>
    <div class="bar">
      <div class="tabs">
        <button v-if="allowed('媒体整理')" :aria-pressed="tab === 'review'" @click="tab = 'review'">
          待确认 {{ files.length }}
        </button>
        <button v-if="allowed('下载管理')" :aria-pressed="tab === 'downloads'" @click="tab = 'downloads'">
          下载队列
        </button>
        <button v-if="allowed('媒体整理')" :aria-pressed="tab === 'history'" @click="tab = 'history'">
          最近整理
        </button>
      </div>
      <a v-if="tab === 'history'" class="link" :href="classic('history')">全部历史 <ArrowUpRight /></a>
      <a v-else-if="tab === 'downloads'" class="link" :href="classic('downloading')"
        >下载管理 <ArrowUpRight
      /></a>
    </div>
    <template v-if="tab === 'review'">
      <Notice
        v-if="!file"
        :busy="unknown.isFetching.value"
        :error="unknown.error.value"
        empty="没有待确认的文件"
        @retry="unknown.refetch()"
      />
      <div v-else class="inbox">
        <div class="review-list">
          <button
            class="activity"
            v-for="entry in files"
            :key="entry.id"
            :class="{ selected: file.id === entry.id }"
            :aria-pressed="file.id === entry.id"
            @click="selectFile(entry.id)"
          >
            <CircleHelp /><span
              ><strong>{{ entry.path.split('/').pop() || entry.path }}</strong
              ><small>{{ entry.sync_mode || '等待识别' }}</small></span
            >
          </button>
        </div>
        <FileReview :key="JSON.stringify(file)" :file="file" @handoff="handoff" />
      </div>
    </template>
    <RecentTransfers v-else-if="tab === 'history'" />
    <template v-else>
      <label class="library-filter"
        ><ArrowDownToLine /><input type="search" v-model="query" placeholder="筛选下载任务"
      /></label>
      <p class="error" v-if="controlError" role="alert">{{ controlError }}</p>
      <Notice
        v-if="failure || !matches.length"
        :busy="waiting"
        :error="failure"
        :empty="query ? '没有匹配项' : '当前没有下载任务'"
        @retry="refresh"
      />
      <article
        v-for="task in matches.slice(0, limit)"
        :key="task.id"
        v-display="task.name"
        :data-task="task.id"
        class="transfer"
      >
        <Poster :src="details.get(task.id)?.image" />
        <span>
          <strong>{{ details.get(task.id)?.title || task.name || task.id }}</strong>
          <small v-if="details.get(task.id)?.title && details.get(task.id)?.title !== task.name">{{
            task.name
          }}</small>
          <small>{{
            [
              submitted.has(task.id) ? '等待下载器确认' : states[task.state] || '处理中',
              task.download_speed ? '↓ ' + task.download_speed : '',
              task.upload_speed ? '↑ ' + task.upload_speed : '',
              task.eta_text,
            ]
              .filter(Boolean)
              .join(' · ')
          }}</small>
        </span>
        <div class="meter" v-if="!task.noprogress">
          <span class="progress"><i :style="{ width: progress(task.progress) + '%' }"></i></span
          >{{ progress(task.progress) }}%
        </div>
        <button
          v-if="!task.nomenu"
          class="small"
          :aria-label="task.state === 'Stoped' ? '继续下载' : '暂停下载'"
          :disabled="!!failure || submitted.has(task.id)"
          @click="control(task)"
        >
          <Play v-if="task.state === 'Stoped'" /><Pause v-else />
        </button>
      </article>
      <button class="alternate" v-if="matches.length > limit" @click="limit += 30">显示更多</button>
    </template>
  </section>
</template>
