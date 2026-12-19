import test from 'node:test'
import assert from 'node:assert/strict'
import { assignSeats, drawThree, tonightDeck } from '../src/tonight.ts'

function film(key, runtime_minutes, ...genres) {
  return { key, item_id: key, local: true, runtime_minutes, genres }
}
const prefs = { duration: '不限', genre: '不限', mood: '不限' }

test('all six seat orders are possible without changing the ranked movies or inventing a short hand', () => {
  const ranked = ['a', 'b', 'c'].map(key => film(key, 100))
  const orders = new Set()
  for (const first of [0, 0.5, 0.99]) {
    for (const second of [0, 0.99]) {
      const rolls = [first, second]
      orders.add(assignSeats(ranked, () => rolls.shift()).map(item => item.key).join(''))
    }
  }
  assert.deepEqual(orders, new Set(['abc', 'acb', 'bac', 'bca', 'cab', 'cba']))
  assert.deepEqual(ranked.map(item => item.key), ['a', 'b', 'c'])
  assert.deepEqual(assignSeats([]), [])
})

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
  assert.deepEqual(drawThree(deck, prefs), { cards: [], canShuffle: false })
})

test('genre is mandatory, with no substitutions for a short hand', () => {
  const deck = [film('a', 110, ' 科幻 '), film('b', 89, 'Science Fiction'), film('c', 90, '剧情')]
  const science = { ...prefs, genre: '科幻奇幻' }
  assert.deepEqual(drawThree(deck, science), { cards: [], canShuffle: false })
  deck.push(film('d', 87, 'Fantasy'))
  const hand = drawThree(deck, science)
  assert.equal(hand.canShuffle, false)
  assert.deepEqual(new Set(hand.cards.map((f) => f.key)), new Set(['a', 'b', 'd']))
})

test('a new group favors fresh films without changing the selected genre', () => {
  const previous = ['a', 'b', 'c'].map(key => film(key, 90, 'Drama'))
  const extra = ['d', 'e', 'f'].map(key => film(key, 155, 'Drama'))
  const drama = { ...prefs, duration: '少于 105 分钟', genre: '剧情爱情' }
  const deck = [...previous, film('other', 90, 'Comedy')]
  const small = drawThree([...deck, extra[0]], drama, previous)
  assert.equal(small.canShuffle, true)
  assert.equal(small.cards[0].key, 'd')
  assert.equal(new Set(small.cards.map(f => f.key)).size, 3)
  const full = drawThree([...deck, ...extra], drama, previous)
  assert.deepEqual(full.cards.map(f => f.key).sort(), ['d', 'e', 'f'])
  const again = drawThree([...deck, extra[0]], drama, [previous[0]])
  assert.deepEqual(again.cards.map(f => f.key).sort(), ['b', 'c', 'd'])
})

test('duration takes priority over mood at the iOS boundaries, and missing runtime is not short', () => {
  const deck = [
    film('short', 104),
    film('start', 105),
    film('end', 145, 'Crime'),
    film('long', 146),
    film('unknown', 0, '悬疑'),
  ]
  const first = (duration) => drawThree(deck, { ...prefs, duration, mood: '悬疑' }).cards[0].key
  assert.equal(first('少于 105 分钟'), 'short')
  assert.equal(first('105–145 分钟'), 'end')
  assert.equal(first('超过 145 分钟'), 'long')
  assert.deepEqual(
    drawThree(deck, { ...prefs, duration: '105–145 分钟', mood: '悬疑' }).cards.map((f) => f.key),
    ['end', 'start', 'unknown'],
  )
  assert.deepEqual(
    deck.map((f) => f.key),
    ['short', 'start', 'end', 'long', 'unknown'],
  )
})
