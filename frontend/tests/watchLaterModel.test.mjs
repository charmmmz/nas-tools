import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  addRequest,
  asFilm,
  queuedFor,
  removeRequest,
  sortedEpisodes,
  undoCandidate,
} from '../src/watchLaterModel.ts'

const film = {
  key: 'local:movie',
  title: 'Movie',
  type: 'MOV',
  item_id: 'movie',
  local: true,
  media_server: 'jellyfin',
}
const series = { ...film, type: 'TV', item_id: 'series', title: 'Series', key: 'local:series' }
const episode = { item_id: 'episode', season: 2, episode: 3, played: false, in_progress: false }
const local = { type: 'MOV', mode: 'local', entry_id: 'old', item_id: 'movie', title: 'Movie' }
const remote = { ...local, mode: 'plugin', entry_id: 'new' }
const before = { items: [local], revision: 'binding-A' }
const after = { items: [remote, local], revision: 'binding-A', added: true }

test('submits only the requested identity, without writing progress or implicitly moving a local item', () => {
  assert.deepEqual(addRequest(film, 'plugin'), { action: 'add', mode: 'plugin', item_id: 'movie' })
  assert.deepEqual(addRequest(film, 'local'), { action: 'add', mode: 'local', item_id: 'movie' })
  assert.deepEqual(removeRequest(remote), {
    action: 'remove',
    mode: 'plugin',
    item_id: 'movie',
    entry_id: 'new',
  })
  assert.equal(addRequest({ ...film, local: false }, 'plugin'), undefined)
  assert.equal(addRequest({ ...film, media_server: 'emby' }, 'local'), undefined)
  assert.equal(addRequest({ ...film, item_id: '' }, 'plugin'), undefined)
  assert.equal(addRequest({ ...film, progress_percent: 20 }, 'plugin'), undefined)
  assert.equal(addRequest({ ...film, progress_percent: 20 }, 'local').item_id, 'movie')
})

test('cross-device TV requires a specific unplayed playable episode, local TV stays a series', () => {
  assert.deepEqual(addRequest(series, 'local', episode), { action: 'add', mode: 'local', item_id: 'series' })
  assert.deepEqual(addRequest(series, 'plugin', episode), {
    action: 'add',
    mode: 'plugin',
    item_id: 'episode',
  })
  for (const invalid of [
    undefined,
    { ...episode, item_id: 'series' },
    { ...episode, item_id: '' },
    { ...episode, played: true },
    { ...episode, in_progress: true },
  ]) {
    assert.equal(addRequest(series, 'plugin', invalid), undefined)
  }
  const special = { ...episode, season: 0, episode: 0, item_id: 'special' }
  const first = { ...episode, episode: 1, item_id: 'first' }
  const input = [episode, special, first, { ...first, item_id: '' }, { ...first, season: -1 }]
  assert.deepEqual(sortedEpisodes(input), [special, first, episode])
  assert.equal(input[0], episode)
})

test('only an explicit same-title local entry may be moved after confirmation', () => {
  const change = addRequest(film, 'plugin', undefined, local)
  assert.deepEqual(change, { action: 'add', mode: 'plugin', item_id: 'movie', move_entry_id: 'old' })
  assert.equal(undoCandidate(before, after, change), undefined)
  assert.equal(addRequest(film, 'local', undefined, local), undefined)
  assert.equal(addRequest(film, 'plugin', undefined, remote), undefined)
  assert.equal(addRequest(film, 'plugin', undefined, { ...local, item_id: 'other' }), undefined)
  assert.equal(addRequest(film, 'plugin', undefined, { ...local, entry_id: '' }), undefined)
  assert.equal(addRequest(series, 'plugin', episode, local), undefined)
  assert.deepEqual(addRequest(series, 'plugin', episode, { ...local, type: 'TV', item_id: 'series' }), {
    action: 'add',
    mode: 'plugin',
    item_id: 'episode',
    move_entry_id: 'old',
  })
})

test('undo only targets a newly acknowledged entry from this exact binding and destination', () => {
  const change = addRequest(film, 'plugin')
  assert.equal(undoCandidate(before, after, change), remote)
  assert.equal(undoCandidate(after, after, change), undefined)
  for (const stale of [
    { added: false },
    { added: undefined },
    { revision: 'binding-B' },
    { items: [local] },
    { items: [{ ...remote, item_id: 'other' }] },
  ])
    assert.equal(undoCandidate(before, { ...after, ...stale }, change), undefined)
  assert.equal(undoCandidate(before, after, removeRequest(local)), undefined)
})

test('pending single episodes retain a series target, exact episode identity and zero invented progress', () => {
  const item = {
    ...remote,
    type: 'TV',
    item_id: 'episode',
    series_id: 'series',
    title: 'Series',
    season: 2,
    episode: 3,
  }
  const items = [remote, item, { ...item, item_id: 'episode2', entry_id: 'entry2', episode: 4 }]
  assert.deepEqual(queuedFor(items, series), items.slice(1))
  assert.deepEqual(queuedFor(items, film), [remote])
  assert.deepEqual(queuedFor(items, { ...film, media_server: 'emby' }), [])
  const card = asFilm(item, { ...series, tmdbid: 24, progress_percent: 46 })
  assert.equal(card.episode, 'S02E03')
  assert.equal(card.key, 'local:episode')
  assert.equal(card.item_id, 'series')
  assert.equal(card.tmdbid, 24)
  assert.equal(card.progress_percent, undefined)
  assert.equal(asFilm({ ...item, season: 0, episode: 0 }).episode, 'S00E00')
})

test('equivalent Jellyfin UUID formats map to one pending entry, without folding arbitrary identifiers', () => {
  const item = { ...remote, item_id: '00112233445566778899aabbccddeeff' }
  const movie = { ...film, item_id: '00112233-4455-6677-8899-AABBCCDDEEFF' }
  assert.deepEqual(queuedFor([item], movie), [item])
  assert.equal(undoCandidate(before, { ...after, items: [item] }, addRequest(movie, 'plugin')), item)
  assert.deepEqual(queuedFor([remote], { ...film, item_id: 'mo-vie' }), [])
})
