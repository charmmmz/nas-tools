import type { Film } from './api'
import type { Version } from './filmDetail'

export const formats = {
  vision: ['Dolby Vision', '杜比视界'],
  atmos: ['Dolby Atmos', '杜比全景声'],
  plus: ['HDR10+', '动态元数据'],
  dtsx: ['DTS:X', '沉浸式音效'],
  hdr: ['HDR10', '静态元数据'],
  ma: ['DTS-HD MA', '无损音频'],
  uhd: ['4K UHD', '3840 × 2160'],
  thd: ['Dolby TrueHD', '无损音频'],
  imax: ['IMAX Enhanced', '增强影音格式'],
  ddp: ['Dolby Digital Plus', '增强型杜比数字'],
} as const
export type Mark = keyof typeof formats
export type Specs = {
  resolution?: string
  effect?: 'vision' | 'hdr' | 'plus' | 'sdr' | ''
  sound?: Mark | ''
  carrier?: Mark | ''
  enhanced?: boolean
  chinese?: boolean | null
  source?: string
  size?: string
}
export type Choice = Specs & { season: number; episode: number; count: number }
export type ShelfItem = Film & { type: 'MOV' | 'TV'; seasons: Record<string, number>; choices: Choice[] }
export type Shelf = { items: ShelfItem[]; server: string; needsIndex: boolean }
export type Edition = Version & Specs & { languages?: string[] }
export type Filters = { resolution: string; effect: string; copies: boolean; subtitles: string }
export const emptyFilters = (): Filters => ({ resolution: '', effect: '', copies: false, subtitles: '' })
export const types = { all: '全部', MOV: '电影', TV: '剧集' }
export type Kind = keyof typeof types
export const sorts = ['最近入库', '上映年份', '按片名']
export const effects = { vision: '杜比视界', hdr: 'HDR10', plus: 'HDR10+', sdr: 'SDR' }
export const fileChoices = { yes: '有中文字幕', no: '无中文字幕' }
export const filterCount = (filters: Filters) => Object.values(filters).filter(Boolean).length

export function matches(v: Specs, count: number, filters: Filters) {
  return (
    (!filters.resolution || v.resolution === filters.resolution) &&
    (!filters.effect || v.effect === filters.effect) &&
    (!filters.copies || count > 1) &&
    (!filters.subtitles || v.chinese === (filters.subtitles === 'yes'))
  )
}
export function pick(item: ShelfItem, filters: Filters) {
  return item.choices.find((v) => matches(v, v.count, filters))
}
export function subset(items: ShelfItem[], keyword: string, filters: Filters) {
  const q = keyword.trim().toLowerCase()
  const filtered = filterCount(filters) > 0
  return items.filter(
    (item) =>
      (!q ||
        [item.title, item.original_title, item.year].some((v) =>
          String(v ?? '')
            .toLowerCase()
            .includes(q),
        )) &&
      (!filtered || !!pick(item, filters)),
  )
}
export function order(items: ShelfItem[], kind: Kind, sort: number) {
  const rows = items.filter((item) => kind === 'all' || item.type === kind)
  if (sort === 1) rows.sort((a, b) => (Number(b.year) || 0) - (Number(a.year) || 0))
  if (sort === 2) rows.sort((a, b) => a.title.localeCompare(b.title, 'zh-CN', { numeric: true }))
  return rows
}

export const markName = (mark?: Mark | '') => (mark ? formats[mark][0] : '')
export function badges(v?: Specs, full = false): Mark[] {
  if (!v) return []
  const result: Mark[] = []
  if (full && v.resolution === '4K') result.push('uhd')
  if (v.effect && v.effect !== 'sdr') result.push(v.effect)
  if (v.enhanced && (full || !v.effect || v.effect === 'sdr')) result.push('imax')
  if (v.sound) result.push(v.sound)
  return result
}
export function guideMarks(v?: Specs) {
  const result = new Set(badges(v, true))
  if (v?.enhanced) result.add('imax')
  if (v?.carrier) result.add(v.carrier)
  return result
}
export function editionText(v: Edition) {
  const sound =
    v.sound === 'atmos' && v.carrier && v.carrier !== v.sound
      ? (v.carrier === 'thd' ? 'TrueHD' : v.carrier === 'ddp' ? 'DD+' : markName(v.carrier)) + ' Atmos'
      : markName(v.sound)
  return [v.effect ? effects[v.effect] : v.range, v.enhanced ? 'IMAX Enhanced' : '', sound || v.audio[0]]
    .filter(Boolean)
    .join(' · ')
}
export function seasonList(f: ShelfItem) {
  return Object.keys(f.seasons)
    .map(Number)
    .filter((n) => n > 0)
    .sort((a, b) => a - b)
}
export function canIdentify(item: Film) {
  return /^[1-9]\d{0,15}$/.test(String(item.tmdbid || ''))
}
