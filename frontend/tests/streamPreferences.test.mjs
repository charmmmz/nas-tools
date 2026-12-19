import { test } from 'node:test'
import { groupAudio } from '../src/library.ts'
import assert from 'node:assert/strict'
import { createStreamPreferences } from '../src/streamPreferences.ts'

function browser() {
  const values = new Map()
  return {
    values,
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
  }
}

test('sections retain explicit choices across panels and reloads, scoped to the account', () => {
  const storage = browser()
  const { section } = createStreamPreferences('one', storage)
  const library = section('audio', true)
  assert.equal(library.value, true)
  assert.equal(section('otherLanguages', true).value, true)
  assert.equal(section('otherLanguages', false).value, false)
  assert.equal(storage.values.size, 0)
  section('audio', true).value = false
  assert.equal(library.value, false)
  section('video').value = true
  section('file').value = true
  section('subtitles', true).value = false
  section('subtitleComments').value = true
  const reopened = createStreamPreferences('one', storage)
  assert.equal(reopened.section('audio', true).value, false)
  assert.equal(reopened.section('video').value, true)
  assert.equal(reopened.section('file').value, true)
  assert.equal(reopened.section('subtitles', true).value, false)
  assert.equal(reopened.section('subtitleComments').value, true)
  assert.equal(createStreamPreferences('two', storage).section('audio', true).value, true)
})

test('row choices follow display order within each kind across titles, versions and legacy servers', () => {
  const storage = browser()
  const { section } = createStreamPreferences('one', storage)
  const first = groupAudio({file_key: 'first', audio_tracks: [
    {id: 0, label: 'FLAC', language: 'eng', is_default: true},
    {id: 7, label: 'Atmos', language: 'eng', is_best: true},
    {id: 8, label: 'Isolated Score'},
    {id: 9, label: 'Commentary', commentary: true},
  ]}).sections.flatMap(s => s.rows)
  assert.deepEqual(first.map(t => t.id), [7, 0, 8, 9])
  section(first[0].disclosureKey, true).value = false
  section(first[1].disclosureKey).value = true
  section(first[3].disclosureKey).value = true
  assert.equal(section(first[2].disclosureKey).value, false)
  section('subtitle.main.0').value = true
  const next = groupAudio({audio_tracks: [
    {id: 9, label: 'AAC', language: 'fra'},
    {id: 7, label: 'Commentary', commentary: true},
  ]}).sections.flatMap(s => s.rows)
  const reopened = createStreamPreferences('one', storage).section
  assert.equal(reopened(next[0].disclosureKey, true).value, false)
  assert.equal(reopened(first[1].disclosureKey).value, true)
  assert.equal(reopened(next[1].disclosureKey).value, true)
  assert.equal(reopened('subtitle.main.0').value, true)
  assert.equal(reopened('subtitle.commentary.0').value, false)
  assert.equal(storage.values.size, 1)
  assert.ok(![...storage.values.values()][0].includes('first'))
})

test('corrupt or unavailable storage leaves disclosures operable', () => {
  const { section } = createStreamPreferences('one', {
    getItem: () => '{"audio":"no"}',
    setItem() { throw new Error('storage unavailable') },
  })
  assert.equal(section('audio', true).value, true)
  section('audio').value = false
  section('audio.main.0').value = true
  assert.equal(section('audio', true).value, false)
  assert.equal(section('audio.main.0').value, true)
})
