import test from 'node:test'
import assert from 'node:assert/strict'
import { drawThree, tonightDeck } from '../src/tonight.ts'

function film(key, runtime_minutes, ...genres) {
  return { key, item_id: key, local: true, runtime_minutes, genres }
}
const prefs = { duration: '不限', genre: '不限', mood: '随缘' }

test('the draw uses distinct local movies outside the continue rail', () => {
  const first = film('a')
  const deck = tonightDeck([
    { id: 'continue', items: [film('unfinished')] },
    { id: 'top_picks', items: [first, { ...film('b'), type: 'TV' }, { ...film('c'), local: false }] },
    { id: 'recent', items: [film('a'), film(''), film('d')] },
  ])
  assert.deepEqual(
    deck.map((f) => f.key),
    ['a', 'd'],
  )
  assert.deepEqual(drawThree(deck, prefs), [])
})

test('genre is mandatory, with no substitutions for a short hand', () => {
  const deck = [film('a', 110, ' 科幻 '), film('b', 89, 'Science Fiction'), film('c', 90, '剧情')]
  const science = { ...prefs, genre: '科幻奇幻' }
  assert.deepEqual(drawThree(deck, science), [])
  deck.push(film('d', 87, 'Fantasy'))
  assert.deepEqual(new Set(drawThree(deck, science).map((f) => f.key)), new Set(['a', 'b', 'd']))
})

test('duration takes priority over mood at the iOS boundaries, and missing runtime is not short', () => {
  const deck = [
    film('short', 104),
    film('start', 105),
    film('end', 145, 'Crime'),
    film('long', 146),
    film('unknown', 0, '悬疑'),
  ]
  const first = (duration) => drawThree(deck, { ...prefs, duration, mood: '烧脑一点' })[0].key
  assert.equal(first('轻松一部'), 'short')
  assert.equal(first('标准片长'), 'end')
  assert.equal(first('沉浸长片'), 'long')
  assert.deepEqual(
    drawThree(deck, { ...prefs, duration: '标准片长', mood: '烧脑一点' }).map((f) => f.key),
    ['end', 'start', 'unknown'],
  )
  assert.deepEqual(
    deck.map((f) => f.key),
    ['short', 'start', 'end', 'long', 'unknown'],
  )
})
