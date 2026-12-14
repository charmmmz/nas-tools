import {
  ArrowDownToLine,
  BookmarkCheck,
  CircleAlert,
  CircleArrowDown,
  CircleCheck,
  CircleHelp,
  Clock3,
  FolderCheck,
  Pause,
  Plus,
  Send,
} from '@lucide/vue'
import type { Download } from './api'

export const status = {
  match: ['订阅命中', BookmarkCheck, 'saved'],
  manual: ['手动添加', Plus, ''],
  submitted: ['已提交下载', Send, 'blue'],
  running: ['下载中', ArrowDownToLine, 'blue'],
  queued: ['排队中', Clock3, ''],
  paused: ['已暂停', Pause, ''],
  awaiting: ['订阅命中', BookmarkCheck, 'saved'],
  complete: ['下载完成', CircleArrowDown, 'blue'],
  sorted: ['整理完成', FolderCheck, ''],
  ready: ['已入库', CircleCheck, 'green'],
  download_error: ['下载失败', CircleAlert, 'issue'],
  missing: ['未找到任务', CircleHelp, 'issue'],
  unlinked: ['下载待核对', CircleHelp, 'issue'],
  transfer_error: ['整理失败', CircleAlert, 'issue'],
  conflict: ['整理失败', CircleAlert, 'issue'],
} as const
export type Stage = keyof typeof status
export type Activity = {
  delivery?: 'link' | 'save'
  tmdbid?: string
  id: number
  revision: number
  unread: boolean
  shared: boolean
  state: Stage
  title: string
  original_title?: string
  image?: string
  backdrop?: string
  year?: string
  episode?: string
  resolution?: string
  effect?: string
  client?: string
  subscription: boolean
  size?: string
  type: 'MOV' | 'TV'
  files?: string[]
  live?: { progress: number; at: number; speed: number } | null
  events: { kind: Stage; time: number; detail: string }[]
  conflict?: { old: string; new: string; oldSize: number; newSize: number }
}
export type Inbox = {
  items: Activity[]
  unread: number
  issues: number
  more: boolean
  revision: number
}
export const tabs = { all: '全部', unread: '未读', active: '进行中', issues: '待处理' }
export type Tab = keyof typeof tabs
export const labels: Record<string, string> = {
  pause: '暂停',
  resume: '继续',
  organize: '立即整理',
  keep: '保留两个版本',
  sync: '同步片库',
}
export const toolsLink = { path: '/activity', query: { tools: '1' } }
export function task(item: Activity): Download {
  return { id: String(item.id), state: 'Downloading', name: item.title, progress: item.live?.progress }
}
export function time(seconds: number) {
  return new Date(seconds * 1000).toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
}
export function day(seconds: number) {
  const stamp = new Date(seconds * 1000)
  const date = new Date()
  if (date.toDateString() === stamp.toDateString()) return '今天'
  date.setDate(date.getDate() - 1)
  if (date.toDateString() === stamp.toDateString()) return '昨天'
  return stamp.toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', year: 'numeric' })
}
export function volume(bytes: number) {
  return bytes >= 1024 ** 3
    ? (bytes / 1024 ** 3).toFixed(1) + ' GB'
    : bytes >= 1024 ** 2
      ? (bytes / 1024 ** 2).toFixed(1) + ' MB'
      : Math.round(bytes / 1024) + ' KB'
}
