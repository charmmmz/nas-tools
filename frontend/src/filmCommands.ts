import type { Film } from './api'

// Only propagate a single, known episode. Season packs must remain a season search.
export function filmTarget(film?: Film) {
  const id = String(film?.tmdbid || '')
  const name = (film?.display_title || film?.title || '').trim()
  if (!film || !/^(DB:)?[1-9]\d{0,15}$/.test(id) || !name || name.length > 250) return
  const base = { type: film.type || 'MOV', id, title: name }
  if (base.type === 'MOV') return { ...base, season: undefined, episode: undefined }
  if (base.type !== 'TV') return
  const tag = film.episode?.match(/^S(\d{1,3})(?:\s*E(\d{1,4}))?$/i)
  const season = Number(String(film.season || tag?.[1] || 1).replace(/^S/i, ''))
  if (!Number.isInteger(season) || season < 1 || season > 999) return
  const episode = tag && Number(tag[1]) === season ? Number(tag[2]) || undefined : undefined
  return { ...base, season, episode }
}
