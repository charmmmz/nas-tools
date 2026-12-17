const aliases = new Map(
  Object.entries({
    豆瓣: 'douban',
    评分: 'vote',
    媒体库: 'library',
    烂番茄: 'rotten_tomatoes',
    爆米花: 'rotten_popcorn',
    rt: 'rotten_tomatoes',
    tomatoes: 'rotten_tomatoes',
    rottentomatoes: 'rotten_tomatoes',
    popcorn: 'rotten_popcorn',
    audience: 'rotten_popcorn',
    mc: 'metacritic',
    mc_user: 'metacritic_user',
    metacriticuser: 'metacritic_user',
    mdb: 'mdblist',
    ebert: 'rogerebert',
    roger_ebert: 'rogerebert',
    mal: 'myanimelist',
  }),
)
export function providerKey(source: string) {
  const name = source.trim().toLowerCase().replaceAll(' ', '_')
  return aliases.get(name) || name
}

export type Score = { label: string; source?: string; display: string; url?: string }
const names = new Map(
  Object.entries({
    rotten_tomatoes: 'RT',
    rotten_popcorn: 'Popcorn',
    douban: 'Douban',
    vote: 'Rating',
    library: 'Library',
  }),
)

function scoreKey(score: Score) {
  const key = providerKey(score.source || score.label || '')
  // Local community ratings arrive as a generic vote with a library label.
  return key === 'vote' && providerKey(score.label || '') === 'library' ? 'library' : key
}

export function ratingLabel(score: Score, key = scoreKey(score)) {
  return names.get(key) || score.label || key
}

export function isVisibleRating(score?: Score): score is Score {
  return !!score?.display && scoreKey(score) !== 'mdblist'
}

export function filmScores({
  seed,
  vote,
  extra,
  id,
  tv,
  media,
  server,
}: {
  seed?: Score
  vote?: number
  extra?: Score[]
  id: string
  tv: boolean
  media?: string
  server?: string
}) {
  const results: { name: string; label: string; display: string; href?: string }[] = []
  const seen = new Set<string>()
  const numeric = /^[1-9]\d{0,15}$/.test(id)
  const available = seed ? [seed] : []
  if (id && Number(vote) > 0 && Number(vote) <= 10) {
    if (numeric) available.push({ label: 'TMDB', display: Number(vote).toFixed(1) })
    else if (/^DB:[1-9]\d{0,15}$/.test(id)) available.unshift({ label: 'Douban', display: Number(vote).toFixed(1) })
  }
  for (const score of [...available, ...(extra ?? [])]) {
    if (!isVisibleRating(score)) continue
    const display = String(score.display ?? '').trim()
    const key = scoreKey(score)
    if (!key || !display || /^0(?:\.0+)?%?$/.test(display) || seen.has(key)) continue
    seen.add(key)
    const label = ratingLabel(score, key)
    let href = score.url?.startsWith('https://') ? score.url : undefined
    if (key === 'tmdb' && numeric) href = 'https://www.themoviedb.org/' + (tv ? 'tv/' : 'movie/') + id
    if (key === 'douban' && /^DB:[1-9]\d{0,15}$/.test(id))
      href = 'https://movie.douban.com/subject/' + id.slice(3) + '/'
    if (key === 'library') href = media || undefined
    results.push({ name: key === 'library' && server ? server : key, label, display, href })
  }
  return results
}

const order = ['douban', 'imdb', 'rotten_tomatoes', 'tmdb', 'rotten_popcorn', 'metacritic', 'letterboxd', 'rogerebert']
function rank(name: string) {
  const position = order.indexOf(name)
  return position < 0 ? order.length : position
}

export const ratingsPerRow = 4

export function detailScores(input: Parameters<typeof filmScores>[0]) {
  const scores = filmScores(input).sort((a, b) => rank(a.name) - rank(b.name))
  const limit = ratingsPerRow * 2
  return {
    primary: scores.slice(0, limit),
    facts: scores.slice(limit),
  }
}

// Vite may inline a small SVG. An unquoted CSS url() breaks on SVG whitespace and parentheses.
export function markURL(asset: string) {
  return 'url("' + asset.replaceAll('"', '%22') + '")'
}
