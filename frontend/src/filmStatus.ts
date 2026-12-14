import { progress, type Film, type Download } from './api'

export type FilmSubscription = {
  id: number
  state?: string
  resolution?: string
  upgrade?: boolean
  season?: string
  total?: number
  lack?: number
  missing?: number[]
}

export type SearchFilm = Film & {
  type: 'MOV' | 'TV'
  tmdbid: string
  season?: number
  library_id?: number
  resolution?: string
  subscriptions?: FilmSubscription[]
}

export type FilmPage = { items: SearchFilm[]; more: boolean; unavailable: string[] }
export type Specs = { resolution: string; codec: string; size: string }

export function collection(film: SearchFilm, resolution?: string) {
  if (!film.local) return ''
  if (film.type === 'MOV') return resolution || film.resolution || ''
  const sub =
    film.subscriptions?.find((s) => Number(s.season?.slice(1)) === film.season) || film.subscriptions?.[0]
  if (!sub?.season || !sub.total || sub.lack == null || sub.lack < 0 || sub.lack > sub.total) return ''
  return 'S' + Number(sub.season.slice(1)) + ' · ' + (sub.total - sub.lack) + '/' + sub.total
}

export function target(task: Download, full = false) {
  if (!task.target?.startsWith('E')) return task.target || ''
  const prefix = full && task.season ? 'S' + task.season + ' · ' : ''
  return full ? prefix + '第 ' + task.target.slice(1).replace(/^0(?=\d)/, '') + ' 集' : task.target
}

export function taskLabel(task: Download) {
  const state = task.state === 'Stoped' ? '已暂停' : task.state === 'Queued' ? '排队中' : '下载中'
  return [target(task, true), state, task.noprogress ? '' : progress(task.progress) + '%']
    .filter(Boolean)
    .join(' · ')
}
