import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import { badges, guideMarks, formats, emptyFilters, pick, subset, order, seasonList } from '../src/library.ts'

const movie = {
  type: 'MOV',
  title: '星际穿越',
  original_title: 'Interstellar',
  year: 2014,
  choices: [
    { count: 2, resolution: '4K', effect: 'vision', chinese: null, sound: 'atmos', carrier: 'thd' },
    { count: 2, resolution: '1080p', effect: 'sdr', chinese: true, sound: 'ma' },
  ],
}
const tv = {
  type: 'TV',
  title: 'The Expanse',
  year: '2015',
  seasons: { 2: 2, 1: 1 },
  choices: [
    { season: 1, episode: 1, count: 1, resolution: '4K', effect: 'plus', chinese: false, sound: 'dtsx' },
    { season: 2, episode: 2, count: 1, resolution: '1080p', effect: 'hdr', chinese: true, sound: 'ddp' },
  ],
}
const all = [movie, tv]
const filters = emptyFilters()
test('query and sort work across all records without mutating the last-added order', () => {
  assert.deepEqual(subset(all, '  INTERSTELLAR ', filters), [movie])
  assert.deepEqual(subset(all, '2015', filters), [tv])
  assert.deepEqual(order(all, 'all', 1), [tv, movie])
  assert.equal(all[0], movie)
  assert.deepEqual(order(all, 'TV', 0), [tv])
  assert.deepEqual(subset([{ ...movie, choices: [] }], '', filters).length, 1)
})
test('combined filters must match a single file and episode, never count episodes as copies', () => {
  assert.equal(pick(movie, { ...filters, effect: 'vision', subtitles: 'yes' }), undefined)
  assert.equal(pick(movie, { ...filters, effect: 'vision', subtitles: 'no' }), undefined)
  assert.deepEqual(subset(all, '', { ...filters, copies: true }), [movie])
  assert.deepEqual(subset(all, '', { ...filters, resolution: '4K', subtitles: 'no' }), [tv])
  assert.equal(pick(tv, { ...filters, resolution: '4K', effect: 'hdr' }), undefined)
  assert.deepEqual(seasonList(tv), [1, 2])
  assert.equal(pick(tv, { ...filters, effect: 'hdr' }).season, 2)
})
test('format marks come from one selected source, including separate Atmos carrier', () => {
  assert.deepEqual(badges(movie.choices[0]), ['vision', 'atmos'])
  assert.deepEqual(badges(movie.choices[1], true), ['ma'])
  assert.deepEqual(badges(tv.choices[0], true), ['uhd', 'plus', 'dtsx'])
  assert.deepEqual(badges(tv.choices[1]), ['hdr', 'ddp'])
  assert.deepEqual([...guideMarks(movie.choices[0])], ['uhd', 'vision', 'atmos', 'thd'])
  assert.deepEqual(badges(undefined), [])
  assert.equal(Object.keys(formats).length, 10)
  for (const id of Object.keys(formats)) {
    const svg = readFileSync(new URL('../src/assets/formats/' + id + '.svg', import.meta.url), 'utf8')
    assert.match(svg, /<svg[\s>]/)
    assert.doesNotMatch(svg, /<(image|script|foreignObject|animate)\b|\bon(load|error)\s*=|\bhref=["'](?!#)/i)
  }
})
