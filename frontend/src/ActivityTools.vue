<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { useInfiniteQuery, useQuery } from '@tanstack/vue-query'
import { useRoute, useRouter } from 'vue-router'
import {
  Plus,
  Search,
  ListFilter,
  ChevronLeft,
  ChevronRight,
  ArrowDown,
  ArrowUp,
  Pause,
  Play,
  Trash2,
  Inbox,
  ListChecks,
  Folder,
} from '@lucide/vue'
import { allowed, classic, request, progress } from './api'
import { status, type Inbox as Records } from './activity'
import {
  act,
  description,
  jobTitle,
  marks,
  payload,
  useQueue,
  speed,
  eta,
  bytes,
  type Job,
  type JobFile,
} from './queue'
import QueueRow from './QueueRow.vue'
import QueueDialog from './QueueDialog.vue'
import RecentTransfers from './RecentTransfers.vue'
import Notice from './Notice.vue'
import Art from './Art.vue'
import FormatMark from './FormatMark.vue'
const route = useRoute(),
  router = useRouter()
const {
  rows,
  running,
  totals,
  client,
  query: { data, error, isPending },
  control,
  busy,
  refresh,
  message,
} = useQueue()
const can = allowed('下载管理'),
  files = allowed('媒体整理')
const tab = ref(can ? 'queue' : 'transfer'),
  pane = ref(0),
  picked = ref(''),
  limit = ref(30)
const find = ref(false),
  word = ref(''),
  filters = ref(false),
  state = ref(''),
  search = ref<HTMLInputElement>()
const adding = ref(false),
  remove = ref<Job>()
const labels = { queue: '队列', seed: '做种', history: '历史' }
const history = useInfiniteQuery({
  queryKey: ['download-history'],
  initialPageParam: 1,
  enabled: computed(() => can && tab.value === 'history'),
  queryFn: ({ pageParam, signal }) =>
    request<{ items: Job[]; more: boolean }>('downloads/history?page=' + pageParam, signal),
  getNextPageParam: (page, all) => (page.more ? all.length + 1 : undefined),
})
const problems = useQuery({
  queryKey: ['queue-issues'],
  enabled: can,
  queryFn: ({ signal }) => request<Records>('activity?tab=issues', signal),
  refetchInterval: 15000,
  staleTime: 0,
})
const seeds = computed(() => rows.value.filter((t) => t.complete))
const source = computed(() =>
  tab.value === 'history'
    ? history.data.value?.pages.flatMap((p) => p.items) || []
    : tab.value === 'seed'
      ? seeds.value
      : running.value,
)
const states = computed(() => [...new Set(source.value.map(description))])
const filtered = computed(() =>
  source.value.filter(
    (t) =>
      (!state.value || description(t) === state.value) &&
      [jobTitle(t), t.name, t.site, t.year, t.episode, t.client]
        .join(' ')
        .toLowerCase()
        .includes(word.value.trim().toLowerCase()),
  ),
)
const current = computed(() => filtered.value.find((r) => r.id === picked.value) || filtered.value[0])
const onPhone = computed(() => !!picked.value && current.value?.id === picked.value)
const archived = computed(() => tab.value === 'history')
const filesQuery = useQuery({
  queryKey: computed(() => ['download-files', current.value?.identity] as const),
  queryFn: ({ signal }) => act<{ items: JobFile[] }>('files', payload(current.value!), signal),
  enabled: computed(() => pane.value === 1 && !!current.value?.identity && !archived.value),
  staleTime: 0,
})
const log = useQuery({
  queryKey: computed(() => ['queue-events', current.value?.activity] as const),
  queryFn: ({ signal, queryKey }) => request<Records>('activity?item=' + queryKey[1], signal),
  enabled: computed(() => pane.value === 2 && !!current.value?.activity),
  staleTime: 0,
})
const attempts = ref<number[]>([])
watch(
  () => current.value?.identity,
  () => {
    pane.value = 0
    attempts.value = []
  },
)
watch(
  () => data.value,
  () => {
    const t = current.value
    if (t && !archived.value) attempts.value = [...attempts.value.slice(-39), t.complete ? t.up : t.down]
  },
)
const chart = computed(() => {
  const a = attempts.value,
    m = Math.max(1, ...a)
  return a.map((n, i) => [(i * 360) / Math.max(1, a.length - 1), 55 - (52 * n) / m].join(',')).join(' ')
})
function change(key: string, id = '') {
  tab.value = key
  picked.value = id
  limit.value = 30
  pane.value = 0
  find.value = false
  filters.value = false
  word.value = ''
  state.value = ''
  message.value = ''
}
watch(
  () => route.fullPath,
  () => {
    const v = String(route.query.view || '')
    if (v === tab.value && (route.query.id || '') === picked.value) return
    change(
      !can || (v === 'transfer' && files) ? 'transfer' : v === 'history' || v === 'seed' ? v : 'queue',
      String(route.query.id || ''),
    )
  },
  { immediate: true },
)
function listTab(key: string) {
  router.replace({ path: '/activity', query: { tools: '1', view: key, client: client.value || undefined } })
  change(key)
}
function backToList() {
  if (!picked.value) return
  picked.value = ''
  router.replace({ path: '/activity', query: { ...route.query, id: undefined } })
}
function select(job: Job) {
  picked.value = job.id
  pane.value = 0
  router.replace({
    path: '/activity',
    query: { ...route.query, id: job.id, view: tab.value, client: client.value || undefined },
  })
}
function move(event: KeyboardEvent, index: number) {
  const jobs = filtered.value
  const n = index + (event.key === 'ArrowDown' ? 1 : -1)
  if (!jobs[n]) return
  const next = (event.currentTarget as HTMLElement).parentElement?.querySelectorAll<HTMLButtonElement>(
    '.dq-pick',
  )[n]
  next?.focus()
  if (!window.matchMedia('(max-width:800px)').matches) select(jobs[n])
}
function searching() {
  find.value = !find.value
  word.value = ''
  filters.value = false
  if (find.value) nextTick(() => search.value?.focus())
}
async function added(id: string, name: string) {
  adding.value = false
  client.value = name
  await router.replace({ path: '/activity', query: { tools: '1', view: 'queue', client: name, id } })
  message.value = '已提交任务，等待下载器确认'
  await refresh()
}
async function removed() {
  remove.value = undefined
  picked.value = ''
  message.value = '已提交移除请求'
  await refresh()
}
</script>
<template>
  <div v-if="tab === 'transfer'" class="inner">
    <div class="dq-line">
      <h1>整理记录</h1>
      <button v-if="can" class="alternate" @click="listTab('queue')">下载管理</button>
    </div>
    <RecentTransfers />
  </div>
  <div v-else class="dq-page" :class="{ detail: onPhone }" @keydown.esc="backToList">
    <section class="dq-left">
      <div class="dq-line">
        <h1>下载管理</h1>
        <button class="primary" @click="adding = true" :disabled="!!error"><Plus />添加任务</button>
      </div>
      <div v-if="error" class="dq-line error" role="alert">
        下载器断线，显示上次记录<button class="link" @click="refresh">重试</button>
      </div>
      <div v-else class="dq-rates">
        <select
          v-if="data && data.clients.length > 1"
          aria-label="切换下载器"
          :value="data.client"
          @change="
            ($event) => {
              client = ($event.target as HTMLSelectElement).value
              listTab('queue')
            }
          "
        >
          <option v-for="c of data.clients" :key="c.id" :value="c.id">{{ c.label }}</option></select
        ><span v-else>共享队列</span> <b><ArrowDown />{{ speed(totals.down) }}</b
        ><b><ArrowUp />{{ speed(totals.up) }}</b>
      </div>
      <div class="dq-tabs">
        <button v-for="(name, key) of labels" :key="key" :aria-pressed="tab === key" @click="listTab(key)">
          {{ name
          }}<small v-if="key !== 'history'">{{ key === 'queue' ? running.length : seeds.length }}</small>
        </button>
        <span></span><button aria-label="搜索任务" @click="searching"><Search /></button>
        <button
          v-if="!archived"
          aria-label="筛选状态"
          :aria-pressed="!!state || filters"
          @click="filters = !filters"
        >
          <ListFilter />
        </button>
      </div>
      <input
        v-if="find"
        ref="search"
        v-model="word"
        type="search"
        placeholder="搜索片名或发布名"
        aria-label="搜索片名或发布名"
        class="dq-find"
        @keydown.esc.stop="searching"
      />
      <div class="dq-filters" v-if="filters || state">
        <button
          v-for="f in ['', ...states]"
          :key="f"
          :aria-pressed="state === f"
          @click="
            () => {
              state = f
              filters = false
            }
          "
        >
          {{ f || '全部' }}
        </button>
      </div>
      <p v-if="message" role="status">{{ message }}</p>
      <div v-if="filtered.length">
        <QueueRow
          v-for="(t, n) in filtered.slice(0, limit)"
          :key="t.id"
          :item="t"
          :selected="current?.id === t.id"
          @pick="select(t)"
          @keydown.up.prevent="move($event, n)"
          @keydown.down.prevent="move($event, n)"
        />
      </div>
      <Notice
        v-else
        :busy="archived ? history.isFetching.value : isPending"
        :error="archived ? history.error.value : error"
        :empty="word || state ? '没有匹配的任务' : archived ? '还没有下载记录' : '列表为空'"
        @retry="archived ? history.refetch() : refresh()"
      />
      <button v-if="filtered.length > limit" class="link" @click="limit += 30">显示更多</button>
      <button
        v-else-if="archived && history.hasNextPage.value"
        class="link"
        :disabled="history.isFetchingNextPage.value"
        @click="
          () => {
            history.fetchNextPage()
            limit += 30
          }
        "
      >
        更早的记录
      </button>
      <div class="dq-line dq-links">
        <RouterLink to="/activity" class="link"><Inbox />我的动态</RouterLink>
        <button v-if="files" class="link" @click="listTab('transfer')"><Folder />整理记录</button>
        <RouterLink to="/activity?tab=issues" class="link"
          ><ListChecks />待处理 {{ problems.data.value?.issues || '' }}</RouterLink
        >
      </div>
    </section>
    <section class="dq-detail" v-if="current">
      <button class="dq-back link" @click="backToList"><ChevronLeft />返回列表</button>
      <div class="dq-hero">
        <Art :key="current.id" :item="{ ...current, key: current.id, title: jobTitle(current) }" />
        <div>
          <em v-if="current.episode || current.year">{{ current.episode || current.year }}</em>
          <h2>{{ jobTitle(current) }}</h2>
          <div class="dq-marks"><FormatMark v-for="mark of marks(current)" :key="mark" :name="mark" /></div>
        </div>
      </div>
      <template v-if="archived">
        <div class="dq-line">
          <h2>下载记录</h2>
          <small>{{ current.date }}</small>
        </div>
        <p>{{ current.name }}</p>
        <small>{{ current.site }} · 记录仅表示已提交下载</small>
      </template>
      <template v-else>
        <div class="dq-line dq-progress">
          <div>
            <strong>{{ current.complete ? current.ratio : progress(current.progress) + '%' }}</strong
            >{{ error ? '上次状态' : current.complete ? '分享率' : description(current) }}
            <small
              >{{
                current.complete
                  ? '已上传 ' + bytes(current.uploaded)
                  : bytes((current.size * (current.progress || 0)) / 100) + ' / ' + bytes(current.size)
              }}
              {{ !error && current.state === 'Downloading' ? eta(current.eta) : '' }}</small
            >
          </div>
          <button
            v-if="!current.nomenu && !['Error', 'Checking', 'Queued'].includes(current.state)"
            class="alternate"
            :disabled="!!error || busy.has(current.id)"
            @click="control(current)"
          >
            <Play v-if="current.state === 'Stoped'" /><Pause v-else />{{
              current.state === 'Stoped' ? '继续' : '暂停'
            }}{{ current.complete ? '做种' : '下载' }}
          </button>
        </div>
        <RouterLink
          v-if="current.issue"
          :to="{ path: '/activity', query: { tab: 'issues', task: current.activity } }"
          class="dq-line dq-call"
          >{{ current.stage && status[current.stage]?.[0] }} <span>去处理 <ChevronRight /></span
        ></RouterLink>
        <div class="dq-tabs">
          <button
            v-for="(v, i) in ['概览', '文件', '记录']"
            :key="v"
            :aria-pressed="pane === i"
            @click="pane = i"
          >
            {{ v }}
          </button>
        </div>
        <div v-if="pane === 0">
          <div v-if="!error" class="dq-rates">
            <b><ArrowDown />{{ speed(current.down) }}</b
            ><b><ArrowUp />{{ speed(current.up) }}</b>
          </div>
          <svg
            v-if="attempts.length > 1 && !error"
            class="dq-wave"
            viewBox="0 0 360 58"
            preserveAspectRatio="none"
            :aria-label="current.complete ? '上传速度' : '下载速度'"
          >
            <polyline :points="chart" fill="none" stroke="currentColor" vector-effect="non-scaling-stroke" />
          </svg>
          <div class="spec">
            下载器 <span>{{ current.client }}</span>
          </div>
          <div v-if="current.seeds != null" class="spec">
            连接 <span>{{ current.seeds }} 个种子 · {{ current.peers ?? '—' }} 个用户</span>
          </div>
          <div v-if="current.added" class="spec">
            添加时间 <span>{{ new Date(current.added * 1000).toLocaleString('zh-CN') }}</span>
          </div>
          <div v-if="current.stage" class="spec">
            个人动态
            <span>{{ status[current.stage]?.[0] }} {{ current.delivery === 'save' ? ' · 仅下载' : '' }}</span>
          </div>
        </div>
        <template v-if="pane === 1">
          <p>{{ current.name }}</p>
          <div v-for="f of filesQuery.data.value?.items" :key="f.name" class="spec">
            {{ f.name }} <small>{{ bytes(f.size) }}</small>
          </div>
          <Notice
            v-if="current.identity && !filesQuery.data.value?.items.length"
            :busy="filesQuery.isFetching.value"
            :error="filesQuery.error.value"
            empty="暂无文件信息"
            @retry="filesQuery.refetch()"
          />
        </template>
        <template v-if="pane === 2">
          <p v-if="!current.activity">共享任务，没有关联到你的个人动态。</p>
          <Notice
            v-else-if="!log.data.value?.items.length"
            :busy="log.isFetching.value"
            :error="log.error.value"
            empty="暂无记录"
            @retry="log.refetch()"
          />
          <div v-for="ev of log.data.value?.items[0]?.events" :key="ev.time + ev.kind" class="spec">
            {{ status[ev.kind]?.[0] }} {{ ev.detail }}
            <small>{{ new Date(ev.time * 1000).toLocaleString('zh-CN') }}</small>
          </div>
        </template>
        <div class="dq-line dq-links">
          <RouterLink
            v-if="current.activity"
            :to="{ path: '/activity', query: { task: current.activity } }"
            class="link"
            ><Inbox />查看动态</RouterLink
          ><span v-else></span>
          <a v-if="current.nomenu" class="link" :href="classic('downloading')">原版下载器</a>
          <button v-else class="link" :disabled="!!error" @click="remove = current">
            <Trash2 />移除任务
          </button>
        </div>
      </template>
    </section>
    <QueueDialog
      v-if="adding || remove"
      :remove="remove"
      @close="
        () => {
          adding = false
          remove = undefined
        }
      "
      @added="added"
      @removed="removed"
    />
  </div>
</template>
