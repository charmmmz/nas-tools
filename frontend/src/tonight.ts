import type { Film, Section } from './api'

// Keep boundaries, genre matches and weights aligned with ForYouDrawBuilder on iOS.
export const lengths = ['不限', '轻松一部', '标准片长', '沉浸长片'] as const
export const genres = {
  不限: [],
  动作冒险: ['action', 'adventure', '动作', '冒险'],
  悬疑犯罪: ['thriller', 'mystery', 'crime', '悬疑', '惊悚', '犯罪'],
  科幻奇幻: ['science fiction', 'sci-fi', 'fantasy', '科幻', '奇幻'],
  喜剧: ['comedy', '喜剧'],
  剧情爱情: ['drama', 'romance', '剧情', '爱情'],
  动画: ['animation', '动画'],
}
export const moods = {
  随缘: [],
  放松一下: ['comedy', 'family', 'animation', 'romance', '喜剧', '家庭', '动画', '爱情'],
  来点刺激: ['action', 'adventure', 'thriller', 'horror', '动作', '冒险', '惊悚', '恐怖'],
  烧脑一点: ['mystery', 'crime', 'science fiction', 'documentary', '悬疑', '犯罪', '科幻', '纪录'],
}
export type DrawPreferences = {
  duration: (typeof lengths)[number]
  genre: keyof typeof genres
  mood: keyof typeof moods
}

export function tonightDeck(sections: Section[]) {
  const seen = new Set<string>()
  const films: Film[] = []
  for (const section of sections) {
    if (section.id === 'continue') continue
    for (const film of section.items) {
      if (!film.local || !film.item_id || film.type === 'TV' || seen.has(film.key)) continue
      seen.add(film.key)
      films.push(film)
    }
  }
  return films
}

export function drawThree(films: Film[], preferences: DrawPreferences) {
  const wanted = genres[preferences.genre]
  const mood = moods[preferences.mood]
  const ranked = []
  for (const film of films) {
    const tags = new Set(film.genres?.map((genre) => genre.trim().toLowerCase()))
    if (wanted.length && !wanted.some((tag) => tags.has(tag))) continue
    const minutes = film.runtime_minutes ?? 0
    const duration = minutes < 105 ? '轻松一部' : minutes <= 145 ? '标准片长' : '沉浸长片'
    const lengthScore = minutes > 0 && duration === preferences.duration ? 8 : 0
    const moodScore = mood.some((tag) => tags.has(tag)) ? 4 : 0
    ranked.push({ film, score: lengthScore + moodScore, random: Math.random() })
  }
  if (ranked.length < 3) return []
  return ranked
    .sort((a, b) => b.score - a.score || a.random - b.random)
    .slice(0, 3)
    .map(({ film }) => film)
}
