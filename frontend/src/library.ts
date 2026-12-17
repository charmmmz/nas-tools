import type { Film } from './api'
import type { AudioTrack, Version } from './filmDetail'

export const formats = {
  vision: ['Dolby Vision', '杜比视界'],
  atmos: ['Dolby Atmos', '杜比全景声'],
  plus: ['HDR10+', '动态元数据'],
  dtsx: ['DTS:X', '沉浸式音效'],
  hdr: ['HDR10', '静态元数据'],
  ma: ['DTS-HD MA', '无损音频'],
  uhd: ['4K UHD', '3840 × 2160'],
  fhd: ['FHD', '1080p'],
  hd: ['HD', '720p'],
  sd: ['SD', '480p / 576p'],
  thd: ['Dolby TrueHD', '无损音频'],
  imax: ['IMAX Enhanced', '增强影音格式'],
  dd: ['Dolby Digital', '杜比数字'],
  ddp: ['Dolby Digital Plus', '增强型杜比数字'],
  thdatmos: ['Dolby TrueHD + Atmos', 'TrueHD 全景声'],
  ddpatmos: ['Dolby Digital Plus + Atmos', 'Digital Plus 全景声'],
} as const
export type Mark = keyof typeof formats
export const formatGroups = {
  画面: ['uhd', 'fhd', 'hd', 'sd', 'vision', 'hdr', 'plus', 'imax'],
  声音: ['atmos', 'thd', 'dtsx', 'dd', 'ddp', 'ma'],
  全景声组合: ['thdatmos', 'ddpatmos'],
} as const satisfies Record<string, readonly Mark[]>
export type Specs = {
  resolution?: string
  effect?: 'vision' | 'hdr' | 'plus' | 'sdr' | ''
  sound?: Mark | ''
  carrier?: Mark | ''
  enhanced?: boolean
  chinese?: boolean | null
  lossless_surround?: boolean | null
  source?: string
  size?: string
}
export type Choice = Specs & { season: number; episode: number; count: number }
export type ShelfItem = Film & { type: 'MOV' | 'TV'; seasons: Record<string, number>; choices: Choice[] }
export type Shelf = { items: ShelfItem[]; server: string; needsIndex: boolean }
export type Edition = Version & Specs & { languages?: string[] }
export type Filters = { resolution: string; effect: string; copies: boolean; lossless: boolean; subtitles: string }
export const emptyFilters = (): Filters => ({ resolution: '', effect: '', copies: false, lossless: false, subtitles: '' })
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
    (!filters.lossless || v.lossless_surround === true) &&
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
export function audioMark({ sound, carrier }: Pick<Specs, 'sound' | 'carrier'>): Mark | undefined {
  if (sound === 'atmos' && carrier === 'thd') return 'thdatmos'
  if (sound === 'atmos' && carrier === 'ddp') return 'ddpatmos'
  return sound || carrier || undefined
}

type ListSpecs = Pick<Specs, 'resolution' | 'sound' | 'carrier' | 'enhanced'> & {
  effect?: string
  inferred?: string[]
}
type PictureBadge = { mark: Mark; text?: never } | { text: string; mark?: never }
export type ListFormats = { picture: PictureBadge[]; audio?: Mark; label: string }

const resolutionMarks = new Map<string, Mark>([
  ['4k', 'uhd'], ['2160p', 'uhd'], ['1080p', 'fhd'], ['720p', 'hd'], ['576p', 'sd'], ['480p', 'sd'],
  ['fhd', 'fhd'], ['hd', 'hd'], ['sd', 'sd'],
])
const resolutionMark = (value?: string) => resolutionMarks.get(value?.trim().toLowerCase() ?? '')

// Search returns display names, while the shelf returns the short effect codes.
const rangeMarks = new Map<string, Mark>([
  ['vision', 'vision'], ['dv', 'vision'], ['dolby vision', 'vision'],
  ['hdr', 'hdr'], ['hdr10', 'hdr'], ['plus', 'plus'], ['hdr10+', 'plus'],
])

export function listFormats(spec?: ListSpecs, layout: 'list' | 'poster' = 'list'): ListFormats | undefined {
  if (!spec) return
  const picture: PictureBadge[] = []
  const resolution = resolutionMark(spec.resolution)
  if (resolution) picture.push({ mark: resolution })
  else if (spec.resolution) picture.push({ text: spec.resolution })
  const effect = spec.effect?.toLowerCase()
  const range = effect && rangeMarks.get(effect)
  if (range) picture.push({ mark: range })
  else if (layout === 'list' && spec.effect) picture.push({ text: effect === 'sdr' ? 'SDR' : spec.effect })
  // A poster has room for one picture mark alongside the resolution.
  if (spec.enhanced && (layout === 'list' || !range)) picture.push({ mark: 'imax' })
  const audio = spec.inferred?.includes('audio') ? undefined : audioMark(spec)
  if (!picture.length && !audio) return
  const names = picture.map(b => b.mark ? markName(b.mark) : b.text)
  if (audio) names.push(markName(audio))
  return { picture, audio, label: names.join(' · ') }
}

export function activityFormats(item: { state: string; formats?: ListSpecs; resolution?: string; effect?: string }) {
  if (item.state === 'ready') return listFormats(item.formats)
  // Older servers provide release fields only. Never advertise a soundtrack from a release name.
  const { resolution, effect } = item.formats ?? item
  return listFormats({ resolution, effect })
}

export function searchFormats(film: Film & ListSpecs, fallback?: string) {
  if (!film.local || (film.type === 'TV' && !film.spec_episode)) return
  // Never splice the resolution of a different version into indexed badges.
  return listFormats(film) ?? listFormats({ resolution: fallback })
}

const audioCodecs: Record<string, Mark> = {
  'DTS-HD MA': 'ma',
  TrueHD: 'thd',
  'Dolby Digital': 'dd',
  'DD+': 'ddp',
}
const languageNames = new Intl.DisplayNames('zh-CN', { type: 'language', fallback: 'none' })
const layouts: Record<number, string> = { 1: '1.0', 2: '2.0', 6: '5.1', 8: '7.1' }
function channelsOf(track: AudioTrack) {
  if (track.channel_label != null) return track.channel_label
  const layout = track.layout?.split('(')[0]
  if (layout && /^\d+\.\d/.test(layout)) return layout
  const n = track.channels
  return n ? layouts[n] || n + ' 声道' : layout || ''
}

function describeTrack(track: AudioTrack, raw: string) {
  const title = track.title || raw || track.label
  const carrier = audioCodecs[track.codec]
  const sound = track.spatial === 'Dolby Atmos' ? 'atmos' : track.spatial === 'DTS:X' ? 'dtsx' : carrier
  const language = track.language === 'cmn' ? '普通话' :
    /^[a-z]{2,3}(-[a-z]{2}|-[a-z]{4})?$/i.test(track.language) && languageNames.of(track.language)
  return {
    id: track.id,
    title,
    detail: track.label,
    name: language || '音轨 ' + (track.id + 1),
    mark: audioMark({ sound, carrier }),
    codec: track.codec || track.spatial || '',
    lossless: track.lossless === true,
    channels: channelsOf(track),
    commentary: track.commentary ?? /commentary|评论音轨|解说音轨|講評/i.test(title),
    preferred: track.is_default,
    best: track.is_best,
  }
}
export type AudioRow = ReturnType<typeof describeTrack>

export function groupAudio(version: Edition) {
  const rows = version.audio_tracks?.length
    ? version.audio_tracks.map((track, i) => describeTrack(track, version.audio[i]))
    : version.audio.map((title, id): AudioRow => ({
        id, title, detail: '', name: title, mark: version.audio.length === 1 ? audioMark(version) : undefined,
        codec: '', channels: '', lossless: false, commentary: /commentary|评论音轨/i.test(title),
        preferred: false, best: false,
      }))
  const main = rows.filter(t => !t.commentary)
  const comments = rows.filter(t => t.commentary)
  // Preserve every language's original title, even for two tracks with the same language.
  const groups = new Map<string, AudioRow[]>()
  for (const track of main) {
    const format = track.mark || track.codec
    const key = format && track.channels ? [format, track.channels, track.lossless].join(':') : 'track:' + track.id
    const group = groups.get(key) || []
    group.push(track)
    groups.set(key, group)
  }
  return {
    primary: rows.find(t => t.preferred) || main.find(t => t.best) || main[0] || comments[0],
    groups: [...groups.values()],
    comments,
  }
}
export function badges(v?: Specs, full = false): Mark[] {
  if (!v) return []
  const result: Mark[] = []
  if (full && v.resolution === '4K') result.push('uhd')
  if (v.effect && v.effect !== 'sdr') result.push(v.effect)
  if (v.enhanced && (full || !v.effect || v.effect === 'sdr')) result.push('imax')
  const audio = audioMark(v)
  if (audio) result.push(audio)
  return result
}
export function guideMarks(v?: Specs) {
  const result = new Set(badges(v, true))
  const resolution = resolutionMark(v?.resolution)
  if (resolution) result.add(resolution)
  if (v?.sound) result.add(v.sound)
  if (v?.carrier) result.add(v.carrier)
  return result
}
export function editionText(v: Edition) {
  const sound =
    (v.sound === 'atmos' || v.sound === 'dtsx') && v.carrier && v.carrier !== v.sound
      ? (v.carrier === 'thd' ? 'TrueHD' : v.carrier === 'ddp' ? 'DD+' : markName(v.carrier)) + (v.sound === 'atmos' ? ' Atmos' : ' + DTS:X')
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
