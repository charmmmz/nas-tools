import { computed, inject, provide, ref, reactive, watch, type InjectionKey } from 'vue'
import { useRoute } from 'vue-router'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { allowed, request, type Download } from './api'
import type { Mark } from './library'
import type { Activity, Stage } from './activity'

export type Job = Download & {
  identity: string
  client: string
  complete: boolean
  title?: string
  type?: 'MOV' | 'TV'
  tmdbid?: string
  year?: string
  episode?: string
  image?: string
  backdrop?: string
  size: number
  up: number
  down: number
  uploaded: number
  added: number
  seeds?: number
  peers?: number
  ratio: number
  eta?: number
  finished?: number
  resolution?: string
  activity?: number
  issue?: boolean
  plan?: Activity['plan']
  removal?: Activity['removal']
  failure?: string
  retry?: boolean
  stage?: Stage
  delivery?: 'save' | 'link'
  date?: string
  site?: string
}
export type JobFile = { name: string; size: number }
export type Choice = { id: string; label: string }
export type DownloadDisk = Choice & { free: number | null; used?: number | null; total?: number | null }
export type Snapshot = { clients: Choice[]; client: string; items: Job[] }
export const destination = (job?: Job) => ({
  path: '/activity',
  query: {
    tools: '1',
    id: job?.id,
    added: job?.added || undefined,
    view: job?.complete ? 'seed' : 'queue',
    client: job?.client,
  },
})
export const payload = (job: Job) => ({ client: job.client, id: job.id, identity: job.identity })
export const act = <T = unknown>(op: string, params: Record<string, unknown>, signal?: AbortSignal) =>
  request<T>('downloads/manager/' + op, signal, params)
export const digits = (n: number) => n.toLocaleString('zh-CN', { maximumFractionDigits: 1 })
export function bytes(n?: number) {
  if (!Number.isFinite(n) || n! < 0) return '—'
  const power = Math.min(4, Math.floor(Math.log2(Math.max(1, n!)) / 10))
  return digits(n! / 1024 ** power) + ' ' + ['B', 'KB', 'MB', 'GB', 'TB'][power]
}
export const speed = (n?: number) => bytes(n || 0) + '/s'
export const eta = (n?: number) =>
  !n || n < 0 || n >= 8640000
    ? ''
    : n < 60
      ? '少于 1 分钟'
      : n < 3600
        ? '约 ' + Math.ceil(n / 60) + ' 分钟'
        : '约 ' + digits(n / 3600) + ' 小时'
export const description = (t: Job) =>
  t.state === 'Metadata'
    ? '等待元数据'
    : t.date
      ? '下载记录'
      : t.state === 'Stoped'
        ? '已暂停'
        : t.state === 'Error'
          ? '异常'
          : t.state === 'Queued'
            ? '排队中'
            : t.state === 'Checking'
              ? '校验中'
              : t.complete
                ? t.up
                  ? '上传中'
                  : '等待连接'
                : '下载中'
export function marks(t: Job) {
  const name = [t.name, t.resolution].join(' ')
  const badges: Mark[] = []
  if (/\b(2160p|4k|uhd)\b/i.test(name)) badges.push('uhd')
  if (/\b(DV|DoVi|Dolby[ .-]?Vision)\b/i.test(name)) badges.push('vision')
  else if (/\bHDR10(?:plus|\+)/i.test(name)) badges.push('plus')
  else if (/\bHDR10\b/i.test(name)) badges.push('hdr')
  if (/truehd/i.test(name)) badges.push(/atmos/i.test(name) ? 'thdatmos' : 'thd')
  else if (/DTS[ .:-]?X\b/i.test(name)) badges.push('dtsx')
  else if (/DTS[ .-]?HD[ .-]?MA/i.test(name)) badges.push('ma')
  else if (/atmos/i.test(name)) badges.push('atmos')
  else if (/\b(DDP|EAC3)/i.test(name)) badges.push('ddp')
  return badges
}
export const jobTitle = (job: Job) =>
  job.title ||
  (/^(?:[a-f0-9]{40}|[a-f0-9]{64})$/i.test(job.name) ? '磁力任务 · ' + job.name.slice(0, 8) : '') ||
  job.name?.split(/[ ._-](?:19\d\d|20\d\d|S\d{1,2}E|2160p|1080p|720p)/i)[0].replace(/[._]/g, ' ') ||
  job.name
const key: InjectionKey<ReturnType<typeof provideQueue>> = Symbol('queue')
export function provideQueue() {
  const route = useRoute(),
    cache = useQueryClient()
  const open = ref(false),
    client = ref(''),
    message = ref(''),
    busy = reactive(new Set<string>())
  const managing = computed(() => route.path === '/activity' && route.query.tools === '1')
  watch(
    () => route.query.client,
    (v) => {
      if (managing.value && typeof v === 'string') client.value = v
    },
    { immediate: true },
  )
  const query = useQuery({
    queryKey: computed(() => ['manager', client.value] as const),
    queryFn: ({ signal, queryKey }) =>
      request<Snapshot>('downloads/manager?client=' + encodeURIComponent(queryKey[1]), signal),
    enabled: allowed('下载管理'),
    staleTime: 0,
    refetchOnWindowFocus: true,
    refetchInterval: computed(() => (open.value || managing.value ? 3000 : 30000)),
  })
  const rows = computed(() => query.data.value?.items || [])
  const running = computed(() => rows.value.filter((t) => !t.complete))
  const totals = computed(() =>
    rows.value.reduce((a, t) => ({ down: a.down + (t.down || 0), up: a.up + (t.up || 0) }), {
      down: 0,
      up: 0,
    }),
  )
  const refresh = async () => {
    await Promise.all([
      query.refetch(),
      cache.invalidateQueries({ queryKey: ['activity'] }),
      cache.invalidateQueries({ queryKey: ['activityCount'] }),
      cache.invalidateQueries({ queryKey: ['download-history'] }),
    ])
  }
  watch([open, managing], ([a, b]) => {
    if (allowed('下载管理') && (a || b)) query.refetch({ cancelRefetch: false })
  })
  async function control(task: Job) {
    if (task.nomenu || busy.has(task.id) || query.error.value) return
    if (task.state === 'Error' && !task.retry) return
    const action = task.state === 'Error' ? 'retry' : task.state === 'Stoped' ? 'resume' : 'pause'
    busy.add(task.id)
    message.value = ''
    try {
      await act(action, payload(task))
      await refresh()
      if (rows.value.find((t) => t.identity === task.identity)?.state === task.state)
        message.value = '已提交，等待下载器更新状态'
    } catch (e) {
      message.value = (e as Error).message
    } finally {
      busy.delete(task.id)
    }
  }
  const state = { query, rows, totals, running, open, client, message, busy, control, refresh }
  provide(key, state)
  return state
}
export function useQueue() {
  return inject(key)!
}
