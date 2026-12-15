import test from 'node:test'
import assert from 'node:assert/strict'
import { filmScores, providerKey, markURL } from '../src/providerMarks.ts'

test('film card keeps provider order, links and unique valid scores', () => {
  const scores = filmScores({
    seed: { source: 'vote', label: '媒体库', display: '8.1' },
    server: 'jellyfin',
    media: 'http://example.test/movie',
    vote: 8.5,
    id: '17',
    tv: false,
    extra: [
      { source: 'tmdb', label: 'TMDB', display: '8.5' },
      { source: 'rotten_tomatoes', label: 'RT', display: '74%', url: 'https://example.test/critic' },
      { source: 'popcorn', label: 'Popcorn', display: '80%', url: 'javascript:ignored' },
      { label: 'IMDb', display: '0.0' },
      { label: 'Ebert', display: ' ' },
    ],
  })
  assert.deepEqual(
    scores.map((s) => s.name),
    ['jellyfin', 'tmdb', 'rotten_tomatoes', 'rotten_popcorn'],
  )
  assert.deepEqual(
    scores.map((s) => s.href),
    [
      'http://example.test/movie',
      'https://www.themoviedb.org/movie/17',
      'https://example.test/critic',
      undefined,
    ],
  )
  assert.deepEqual(
    scores.map((s) => s.label),
    ['Library', 'TMDB', 'RT', 'Popcorn'],
  )
})

test('legacy rating labels render in English without duplicating sources', () => {
  const scores = filmScores({
    id: 'DB:12',
    tv: false,
    vote: 8.5,
    extra: ['豆瓣', '烂番茄', '爆米花', '媒体库', '评分'].map((label) => ({ label, display: '8' })),
  })
  assert.deepEqual(scores.map((s) => s.label), ['Douban', 'RT', 'Popcorn', 'Library', 'Rating'])
})

test('empty catalog, Douban, TV and unrecognized sources', () => {
  assert.deepEqual(filmScores({ tv: false, id: '' }), [])
  assert.equal(
    filmScores({ tv: false, id: 'DB:12', vote: 8.1 })[0].href,
    'https://movie.douban.com/subject/12/',
  )
  assert.equal(filmScores({ tv: true, id: '12', vote: 8.1 })[0].href, 'https://www.themoviedb.org/tv/12')
  assert.equal(filmScores({ tv: false, id: '', seed: { label: 'Cinema', display: 'A' } })[0].label, 'Cinema')
  assert.equal(providerKey('Roger Ebert'), 'rogerebert')
  assert.equal(providerKey('MC User'), 'metacritic_user')
})
test('small inline SVGs remain valid CSS mask URLs', () => {
  assert.equal(
    markURL('data:image/svg+xml,<svg width="10">(text)</svg>'),
    'url("data:image/svg+xml,<svg width=%2210%22>(text)</svg>")',
  )
})
