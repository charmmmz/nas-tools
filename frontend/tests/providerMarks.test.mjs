import test from 'node:test'
import assert from 'node:assert/strict'
import { detailScores, filmScores, isVisibleRating, providerKey, markURL } from '../src/providerMarks.ts'

test('detail puts Douban first, hides the aggregate and keeps direct links', () => {
  const url = 'https://movie.douban.com/subject/1292052/'
  const scores = detailScores({
    tv: false, id: '278', vote: 8.7,
    extra: [
      ...['MDB', 'Letterboxd', 'Popcorn', 'RT', 'IMDb', 'MC', 'Ebert'].map(label => ({ label, display: '8' })),
      { source: 'douban', label: '豆瓣', display: '9.7', url },
      { label: 'Douban', display: '9.6' },
    ],
  })
  assert.deepEqual(scores.primary.map(s => s.name), [
    'douban', 'imdb', 'rotten_tomatoes', 'tmdb', 'rotten_popcorn', 'metacritic', 'letterboxd', 'rogerebert',
  ])
  assert.equal(scores.primary[0].href, url)
  assert.deepEqual(scores.facts, [])
  const direct = detailScores({ id: 'DB:1292052', tv: false, seed: {label: '豆瓣', display: '9.6'}, vote: 9.7 })
  assert.deepEqual(direct.primary, [{name: 'douban', label: 'Douban', display: '9.7', href: url}])
})

test('MDBList never takes a slot in previews, details or overflow facts', () => {
  const seed = { source: 'mdblist', label: 'MDB', display: '76%' }
  assert.equal(isVisibleRating(seed), false)
  assert.equal(isVisibleRating({ label: 'MDBList', display: '76%' }), false)
  assert.equal(isVisibleRating({ label: 'IMDb', display: '7' }), true)
  assert.deepEqual(detailScores({ id: '1', tv: false, seed }), { primary: [], facts: [] })
  const extra = Array.from({ length: 11 }, (_, i) => ({ label: 'site' + i, display: '8' }))
  const scores = detailScores({ id: '1', tv: false, seed, extra })
  assert.equal(scores.primary.length, 8)
  assert.deepEqual(scores.facts.map(s => s.name), ['site8', 'site9', 'site10'])
})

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
