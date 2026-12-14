import type { Version } from './filmDetail'

export type Resource = {
  id: number
  media: string
  tmdbid: string
  kind: string
  episode: string
  site: string
  torrent_name: string
  spec_title: string
  restype: string
  releasegroup: string | null
  respix: string
  size: string | number | null
  seeders: number | null
  video_encode: string
  reseffect: string
  audio_tags: string[]
  downloadvalue: number | null
}
export const weights = [5, 10, 15, 20] as const
export const capabilities = { dv: '4K 杜比视界', truehd: 'Dolby TrueHD', dtsx: 'DTS:X' }
export type Profile = Record<keyof typeof capabilities, boolean> & { device: string; player: string }
export type Preferences = { weight: (typeof weights)[number]; profile: Profile | null }
export const defaults: Preferences = { weight: 15, profile: null }
export const unknown = '未知'
export const labels = {
  source: '片源',
  res: '分辨率',
  codec: '视频编码',
  hdr: '动态范围',
  audio: '音轨',
  subs: '字幕',
  size: '大小',
  site: '站点',
  seeds: '做种',
}
export type Field = keyof typeof labels
export type Specs = Record<Field, string>
export const scoreFields = ['audio', 'res', 'hdr', 'source', 'seeds', 'subs', 'size'] as const

// Rates are relative to the best known format in each category. A missing tag
// remains unknown. In particular a release without an HDR tag need not be SDR.
const audioRates: Record<string, number> = {
  'TrueHD Atmos': 40,
  'DTS:X': 40,
  TrueHD: 36,
  'DTS-HD MA': 34,
  PCM: 34,
  FLAC: 34,
  'DTS-HD': 31,
  'DD+ Atmos': 30,
  DTS: 25,
  'DD+': 23,
  'Dolby Digital': 20,
  AAC: 18,
}
const resRates: Record<string, number> = {
  '4320p': 24,
  '2160p': 24,
  '1080p': 14,
  '1080i': 12,
  '720p': 9,
  '576p': 5,
  '480p': 4,
}
const rangeRates: Record<string, number> = { DV: 16, 'HDR10+': 14, HDR10: 13, HDR: 11, HLG: 11, SDR: 7 }
const sourceRates: Record<string, number> = {
  'UHD Remux': 15,
  Remux: 13,
  'UHD Blu-ray': 12,
  'Blu-ray': 11,
  'WEB-DL': 9,
  WEB: 8,
  BDRip: 8,
  WEBRip: 7,
  HDTV: 5,
  DVD: 4,
}
function resolution(input: string) {
  const value = input.match(/\b(4320p|2160p|1080[pi]|720p|576p|480p|4k|8k)\b/i)?.[1].toLowerCase()
  return value === '4k' ? '2160p' : value === '8k' ? '4320p' : value || unknown
}
function sourceType(input: string, res: string) {
  const uhd = /\bUHD\b/i.test(input) || res === '2160p'
  if (/\bremux\b/i.test(input)) return uhd ? 'UHD Remux' : 'Remux'
  if (/\b(?:blu[ .-]?ray|bd(?:25|50|66|100)?|bdmv)\b/i.test(input)) return uhd ? 'UHD Blu-ray' : 'Blu-ray'
  if (/\bweb[ .-]?dl\b/i.test(input)) return 'WEB-DL'
  if (/\bweb[ .-]?rip\b/i.test(input)) return 'WEBRip'
  if (/\b(?:bd|br)rip\b/i.test(input)) return 'BDRip'
  return input.match(/\b(WEB|HDTV|UHDTV|DVD|DVDRip|HDRip)\b/i)?.[1].toUpperCase() || unknown
}
function dynamicRange(input: string) {
  const dv = /\b(?:dv|dovi|dolby[ .-]?vision)(?:with\w+)?\b|杜比视界/i.test(input)
  const hdr = /hdr10(?:\+|plus)/i.test(input)
    ? 'HDR10+'
    : /hdr10/i.test(input)
      ? 'HDR10'
      : /\bhdr\b/i.test(input)
        ? 'HDR'
        : ''
  if (dv) return hdr ? 'DV / ' + hdr : 'DV'
  return hdr || input.match(/\b(SDR|HLG)\b/i)?.[1].toUpperCase() || unknown
}
function video(input: string) {
  if (/\b(?:hevc|[xh][. ]?265)\b/i.test(input)) return 'HEVC'
  if (/\b(?:avc|[xh][. ]?264)\b/i.test(input)) return 'H.264'
  return input.match(/\b(av1|vp9|vc-?1|mpeg-?2)\b/i)?.[1].toUpperCase() || unknown
}
function videoLabel(codec: string, name: string) {
  const encoded = video(codec || name)
  const label = encoded === unknown ? codec || unknown : encoded
  const depth = (codec + ' ' + name).match(/\b(8|10|12)[ .-]?bit\b/i)
  return depth && encoded !== unknown ? label + ' · ' + depth[1] + ' bit' : label
}
function visual(name: string, pix = '', effect = '', source = '', codec = '') {
  const text = name.replaceAll('_', ' ')
  const res = resolution(pix + ' ' + text)
  return {
    res,
    hdr: dynamicRange(effect + ' ' + text),
    source: sourceType(source + ' ' + text, res),
    codec: videoLabel(codec, text),
  }
}
export function bytes(size: string) {
  const match = size.trim().match(/^(\d+(?:\.\d+)?)\s*([KMGT]?)(?:i?B)?$/i)
  return match ? Number(match[1]) * 1024 ** ' KMGT'.indexOf(match[2].toUpperCase()) : 0
}
function sizeLabel(value: Resource['size']) {
  if (!value) return unknown
  if (typeof value === 'number') return (value / 1024 ** 3).toFixed(1) + ' GB'
  return value.replace(/^(\d+(?:\.\d+)?)\s*([KMGT])(?:i?B)?$/i, '$1 $2B')
}
function subtitleTag(name: string) {
  if (/无(?:中|字)|无内嵌|no[ ._-]?subs?/i.test(name)) return unknown
  if (/中英双字|中英字幕/.test(name)) return '标注中英'
  const simplified = /简中|简体字幕|(?:^|[\W_])CHS(?:$|[\W_])/i.test(name)
  const traditional = /繁中|繁体字幕|(?:^|[\W_])CHT(?:$|[\W_])/i.test(name)
  if (/简繁/.test(name) || (simplified && traditional)) return '标注简繁'
  if (simplified) return '标注简中'
  if (traditional) return '标注繁中'
  return /中文字幕|中字/.test(name) ? '标注中字' : unknown
}
function audioLabel(tags: string[], name: string) {
  if (!tags.length) return unknown
  // Don't attach one channel count to a different track on a multi-audio release.
  if (tags.length === 1 && !/Atmos|DTS:X/.test(tags[0])) {
    const channels = name.match(
      /(?:true[ ._-]?hd|dts(?:[ ._-]*hd(?:[ ._-]*ma)?)?|dd[p+]?|e?ac-?3|aac|flac|l?pcm)[ ._-]*(7\.1|5\.1|2\.0|1\.0)(?!\d)/i,
    )
    if (channels) return tags[0] + ' ' + channels[1]
  }
  return tags.join(' / ')
}

export function librarySpecs(v: Version, server: string): Specs {
  const parsed = visual(v.file)
  const tracks = v.subtitles?.map((s) =>
    s.external && !/外挂|external/i.test(s.label) ? s.label + ' · 外挂' : s.label,
  )
  return {
    res: v.resolution ? resolution(v.resolution) : parsed.res,
    hdr: v.range ? dynamicRange(v.range) : parsed.hdr,
    source: parsed.source,
    codec: v.codec ? videoLabel(v.codec, v.file) : parsed.codec,
    audio: v.audio.join(' / ') || unknown,
    subs: tracks ? tracks.join(' / ') || '无字幕' : unknown,
    size: sizeLabel(v.size),
    site: server,
    seeds: '—',
  }
}

// Only a specific movie or single episode has a comparable library file.
// Keep packs separate even when the search groups them under one title.
export function identity(row: Resource) {
  const kind = row.kind === 'ANI' ? 'TV' : row.kind
  const ep = kind === 'TV' ? row.episode.match(/^S(\d{1,3})\s*E(\d{1,4})$/i) : null
  const season = ep ? Number(ep[1]) : 1
  const episode = ep ? Number(ep[2]) : 0
  const target = JSON.stringify([
    kind,
    row.tmdbid || 'title:' + row.media,
    ep ? [season, episode] : row.episode,
  ])
  const valid =
    /^[1-9]\d{0,15}$/.test(row.tmdbid) && (kind === 'MOV' || (kind === 'TV' && season > 0 && episode > 0))
  return { kind, season, episode, target, valid }
}
const seedRate = (n: number) => (n >= 50 ? 1 : n >= 20 ? 0.8 : n >= 5 ? 0.4 : n > 0 ? 0.2 : 0)

export function evaluate(row: Resource, pref: Preferences = defaults) {
  const { weight, profile } = pref
  const release = row.torrent_name
  const parsed = visual(release, row.respix, row.reseffect, row.restype, row.video_encode)
  const audio = row.audio_tags.filter((tag) => tag && tag !== '未标注')
  const seeds = row.seeders !== null && Number.isInteger(row.seeders) && row.seeders >= 0 ? row.seeders : null
  const specs: Specs = {
    ...parsed,
    audio: audioLabel(audio, release),
    subs: subtitleTag(release),
    size: sizeLabel(row.size),
    seeds: seeds == null ? unknown : String(seeds),
    site: row.site || unknown,
  }
  const { hdr, res, source } = parsed
  const bestAudio = Math.max(0, ...audio.map((tag) => audioRates[tag] || 0))
  const rangeRate = rangeRates[hdr.startsWith('DV') ? 'DV' : hdr]
  const limits = { audio: 35, res: 25, hdr: 15, source: 25 - weight, seeds: weight }
  const points = {
    audio: bestAudio ? Math.round((limits.audio * bestAudio) / 40) : null,
    res: resRates[res] ? Math.round((limits.res * resRates[res]) / 24) : null,
    hdr: rangeRate ? Math.round((limits.hdr * rangeRate) / 16) : null,
    source: sourceRates[source] ? Math.round((limits.source * sourceRates[source]) / 15) : null,
    seeds: seeds === null ? null : Math.round(weight * seedRate(seeds)),
  }
  let total = 0,
    missing = 0
  for (const k of Object.keys(points) as (keyof typeof points)[]) {
    if (points[k] === null) missing += limits[k]
    else total += points[k]
  }
  const issues: string[] = []
  if (profile) {
    if (hdr.startsWith('DV') && !profile.dv) issues.push(capabilities.dv)
    if (audio.some((t) => t.startsWith('TrueHD')) && !profile.truehd) issues.push(capabilities.truehd)
    if (audio.includes('DTS:X') && !profile.dtsx) issues.push(capabilities.dtsx)
  }
  const group = row.releasegroup?.trim() || ''
  const name = [
    res === '2160p' ? '4K' : res,
    source === 'UHD Remux' ? '原盘封装' : source === 'UHD Blu-ray' ? '蓝光' : source,
  ]
    .filter((v) => v !== unknown)
    .join(' ')
  const short = group || row.site || '#' + row.id
  const title = [name, group].filter(Boolean).join(' · ') || release
  const summary = [res === '2160p' ? '4K' : res, source, hdr, specs.audio].filter((v) => v !== unknown)
  const primary = res === unknown && source === unknown ? release : summary.join(' · ')
  return {
    ...identity(row),
    row,
    id: row.id,
    group,
    short,
    title,
    primary,
    specs,
    issues,
    points,
    limits,
    total,
    missing,
    grade: missing === 100 ? '—' : String(total) + (missing ? '+' : ''),
    seeds,
    volume: bytes(specs.size),
  }
}
export type Candidate = ReturnType<typeof evaluate>
export function rank(a: Candidate, b: Candidate) {
  return b.total - a.total || (b.seeds ?? -1) - (a.seeds ?? -1)
}
export function sortCandidates(items: Candidate[], sort: string) {
  if (sort === 'original') return items
  if (sort === 'seeds') return items.sort((a, b) => (b.seeds ?? -1) - (a.seeds ?? -1))
  if (sort === 'small' || sort === 'large')
    return items.sort((a, b) =>
      !a.volume || !b.volume
        ? Number(!a.volume) - Number(!b.volume)
        : (a.volume - b.volume) * (sort === 'small' ? 1 : -1),
    )
  return items.sort(rank)
}
