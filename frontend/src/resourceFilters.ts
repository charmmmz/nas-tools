import type { Candidate } from './resourceScore'

export const filterLabels = {
  site: '站点',
  res: '分辨率',
  source: '片源',
  codec: '编码',
  audio: '音轨',
  promotion: '促销',
  season: '季',
  episode: '集',
}
export type Filter = keyof typeof filterLabels
export const filterKeys = Object.keys(filterLabels) as Filter[]
function expand(range: RegExpMatchArray | null, prefix: 'S' | 'E') {
  if (!range) return []
  const from = Number(range[1]),
    to = Number(range[2] || range[1])
  // Keep a very large pack as a single choice rather than building thousands of options.
  if (to - from > 100 || to < from) return [range[0]]
  return Array.from({ length: to - from + 1 }, (_, i) => prefix + String(from + i).padStart(2, '0'))
}
export function facets(c: Candidate): Record<Filter, string[]> {
  const { site, res, source, codec } = c.specs
  const factor = c.row.downloadvalue
  const sale =
    factor == null
      ? '未知'
      : factor === 0
        ? '免费'
        : factor === 0.5
          ? '半价'
          : factor === 1
            ? '常规'
            : Math.round(factor * 100) + '%'
  const audio = c.row.audio_tags.filter((a) => a && a !== '未标注')
  const season = c.row.episode.match(/\bS(\d{1,3})(?:\s*[-–]\s*S?(\d{1,3}))?/i)
  const episode = c.row.episode.match(/E(\d{1,4})(?:\s*[-–]\s*E?(\d{1,4}))?/i)
  return {
    site: [site],
    res: [res],
    source: [source],
    codec: [codec.split(' · ')[0]],
    audio: audio.length ? audio : ['未知'],
    promotion: [sale],
    season: expand(season, 'S'),
    episode: expand(episode, 'E'),
  }
}
export function filterValues(rows: ReturnType<typeof facets>[], key: Filter) {
  return [...new Set(rows.flatMap((r) => r[key]))].sort((a, b) =>
    a.localeCompare(b, 'zh-CN', { numeric: true }),
  )
}
