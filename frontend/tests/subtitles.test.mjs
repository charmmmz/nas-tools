import assert from 'node:assert/strict'
import test from 'node:test'
import { language, trackNote, filterTracks, groupCaptions } from '../src/subtitles.ts'

const base = { file: '', language: 'eng', label: 'English', format: 'PGS', external: false }
const cn = {
  ...base,
  file: 'Demo.zh-CN.assrt.srt',
  language: 'zh-CN',
  label: 'Chinese (Simplified)',
  format: 'SRT',
  external: true,
  source: 'assrt',
}
const tc = { ...base, language: 'zho', label: 'Chinese (Traditional)' }
const en = { ...base, default: true, sdh: true }
const all = [cn, tc, en]

test('language summaries ignore storage, merge formats and preserve accessibility and commentary', () => {
  const tracks = [
    base,
    en,
    tc,
    cn,
    { ...cn, external: false },
    { ...cn, format: 'ASS' },
    { ...base, forced: true },
    { ...base, language: 'fra', label: 'French' },
    { ...base, label: 'English Commentary 1', commentary: true },
  ]
  const result = groupCaptions(tracks)
  assert.equal(result.summary, '简中 · 繁中 · 英语')
  assert.deepEqual(result.main[0].details, ['SRT / ASS'])
  assert.deepEqual(result.main[0].tracks.map(track => track.external), [true, false, true])
  assert.equal(result.comments[0].tracks.length, 1)
  assert.deepEqual(result.main[2].details, ['PGS', '听障 · PGS', '强制 · PGS'])
  assert.equal(result.other[0].name, '法语')
  assert.deepEqual(result.comments[0].details, ['PGS · 评论 1'])
})
test('unprobed, absent and script-unspecified captions stay distinct', () => {
  assert.equal(groupCaptions(null).summary, '暂无信息')
  assert.equal(groupCaptions([]).summary, '未发现字幕')
  assert.equal(groupCaptions([{ ...tc, label: 'Chinese' }]).summary, '中文')
  assert.equal(groupCaptions([{ ...tc, label: 'Chinese (Cantonese)' }]).summary, '粤语')
  assert.equal(groupCaptions([{ ...cn, language: 'chi', label: 'Chinese' }]).summary, '简中')
  assert.equal(groupCaptions([{ label: 'English SRT', external: false }]).summary, '英语')
})

test('filter subtitles by origin and all search terms', () => {
  assert.deepEqual(filterTracks(all, 0, '中文'), [cn, tc])
  assert.deepEqual(filterTracks(all, 0, '简中 sRt'), [cn])
  assert.deepEqual(filterTracks(all, 2, '中文'), [tc])
  assert.deepEqual(filterTracks(all, 1, 'assrt'), [cn])
  assert.deepEqual(filterTracks(all, 2, 'assrt'), [])
  assert.deepEqual(filterTracks(all, 2, '英语 听障辅助'), [en])
  assert.deepEqual(filterTracks(all, 1, 'demo.zh-cn.'), [cn])
})
test('track names distinguish script, bilingual and missing metadata', () => {
  assert.equal(language(cn), '简体中文')
  assert.equal(language(tc), '繁体中文')
  assert.equal(language({ ...cn, label: '简英' }), '简英双语')
  assert.equal(language({ ...cn, language: '', label: 'Demo.srt', file: 'Demo.srt' }), '语言未知')
  assert.equal(trackNote(en), '默认 · 听障辅助')
})
