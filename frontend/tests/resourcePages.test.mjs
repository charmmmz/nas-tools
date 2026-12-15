import assert from 'node:assert/strict'
import test from 'node:test'
import { facets, filterValues } from '../src/resourceFilters.ts'
import { assessUpgrade, evaluate, upgradeCandidates } from '../src/resourceScore.ts'

const file = {
  size: '20 GB',
  specs: { res: '1080p', hdr: 'SDR', source: 'Blu-ray' },
  audio: ['DTS'],
  audio_tracks: [{ codec: 'DTS' }, { codec: 'TrueHD', spatial: 'Dolby Atmos', commentary: true }],
}
function candidate(overrides = {}, profile = null) {
  return evaluate(
    {
      id: 1,
      kind: 'MOV',
      tmdbid: '42',
      episode: '',
      media: 'Example',
      site: 'One',
      seeders: 28,
      torrent_name: 'Example.REMUX.2160p',
      size: '30 GB',
      audio_tags: ['TrueHD Atmos', 'DD+'],
      specs: { res: '2160p', hdr: 'DV / HDR10', codec: 'HEVC · 10 bit', source: 'UHD Remux' },
      ...overrides,
    },
    { weight: 15, profile },
  )
}

test('release facets retain alternate audio tracks and numeric episode ranges', () => {
  const rows = [
    facets(candidate({ episode: 'S01 E9-E12', downloadvalue: 0 })),
    facets(candidate({ episode: 'S02E04', downloadvalue: 0.5 })),
    facets(candidate({ episode: 'S11', audio_tags: ['未标注'], downloadvalue: null })),
  ]
  assert.deepEqual(filterValues(rows, 'season'), ['S01', 'S02', 'S11'])
  assert.deepEqual(filterValues(rows, 'episode'), ['E04', 'E09', 'E10', 'E11', 'E12'])
  assert.deepEqual(
    rows.map((r) => r.promotion[0]),
    ['免费', '半价', '未知'],
  )
  assert.deepEqual(rows[0].audio, ['TrueHD Atmos', 'DD+'])
  assert.deepEqual(rows[0].codec, ['HEVC'])
  assert.deepEqual(rows[2].audio, ['未知'])
  assert.deepEqual(facets(candidate({ episode: 'S01-S03' })).season, ['S01', 'S02', 'S03'])
  assert.deepEqual(facets(candidate({ episode: 'S01 E01-E9000' })).episode, ['E01-E9000'])
})

test('an upgrade needs positive evidence and a higher score alone cannot create one', () => {
  const actual = assessUpgrade(candidate(), file)
  assert.deepEqual(actual.changes, { res: 'up', audio: 'up', hdr: 'up', source: 'up' })
  assert.equal(actual.extra, 10 * 1024 ** 3)
  const empty = assessUpgrade(candidate({ size: null }), { audio: [] })
  assert.deepEqual(empty.gains, [])
  assert.equal(empty.missing.length, 4)
  assert.equal(empty.extra, null)
  assert.equal(assessUpgrade(candidate(), { ...file, specs: { res: '4320p' } }).changes.res, 'down')
  const trade = assessUpgrade(candidate({ specs: { source: 'WEB-DL', res: '2160p' } }), file)
  assert.deepEqual(trade.loss, ['source'])
  assert.deepEqual(trade.missing, ['hdr'])
})

test('upgrade targets are exact by format, TMDB and episode, including animation', () => {
  const tv = { kind: 'TV', episode: 'S02E03' }
  const rows = [
    candidate(),
    candidate({ id: 2, ...tv }),
    candidate({ id: 3, ...tv, tmdbid: '43' }),
    candidate({ id: 4, ...tv, episode: 'S02 E03-E04' }),
    candidate({ id: 5, ...tv, episode: 'S02' }),
    candidate({ id: 6, ...tv, episode: 'S02 E04' }),
    candidate({ id: 7, ...tv, kind: 'ANI' }),
    candidate({ id: 8, ...tv, episode: 'S03E03' }),
    candidate({ id: 9, tmdbid: '' }),
    candidate({ id: 10, available: false }),
  ]
  assert.deepEqual(
    upgradeCandidates(rows, 'TV:42', 2, 3, file).map((c) => c.id),
    [2, 7],
  )
  assert.deepEqual(
    upgradeCandidates(rows, 'MOV:42', 1, 0, file).map((c) => c.id),
    [1],
  )
})

test('available supported improvements outrank nominally higher scores with device warnings or no seeds', () => {
  const profile = { device: 'Other', player: 'Other', dv: false, truehd: true, dtsx: true }
  const premium = candidate({}, profile)
  const compatible = candidate({ id: 2, specs: { res: '2160p', hdr: 'HDR10', source: 'Remux' } }, profile)
  const stalled = candidate({ id: 3, seeders: 0 }, profile)
  assert.ok(premium.total > compatible.total)
  assert.equal(upgradeCandidates([premium, stalled, compatible], 'MOV:42', 1, 0, file)[0].id, 2)
})
