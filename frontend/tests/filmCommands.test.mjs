import test from 'node:test'
import assert from 'node:assert/strict'
import { filmTarget } from '../src/filmCommands.ts'
import { reviewSelection, reviewQuery } from '../src/reviewSelection.ts'

test('commands retain the provider and selected season, never targeting a stale episode', () => {
  const film = { title: 'Example', type: 'TV', tmdbid: 'DB:42', episode: 'S03 E05' }
  assert.deepEqual(filmTarget(film), { type: 'TV', title: 'Example', id: 'DB:42', season: 3, episode: 5 })
  assert.equal(filmTarget({ ...film, season: 2 }).episode, undefined)
  assert.equal(filmTarget({ ...film, episode: 'S03 E01-E04', season: 3 }).episode, undefined)
  assert.equal(filmTarget({ ...film, tmdbid: '' }), undefined)
  assert.equal(filmTarget({ ...film, season: 1234 }), undefined)
  assert.equal(filmTarget({ ...film, type: 'MOV' }).season, undefined)
})
test('pending context carries only valid task revisions and caps selection at 80', () => {
  assert.deepEqual(reviewQuery({ focus: '12', filter: ' Name ', checked: '1.3,1.3,no,2.4' }), {
    focus: '12',
    filter: 'Name',
    checked: '1.3,2.4',
  })
  assert.equal(
    reviewSelection(Array.from({ length: 100 }, (_, i) => String(i + 1) + '.1').join(',')).length,
    80,
  )
})
