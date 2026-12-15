import { test } from 'node:test'
import assert from 'node:assert/strict'
import { initialChoice, languageMatches, mayWrite } from '../src/subtitleChoices.ts'

test('language defaults include multiple-language packages and keep exact filtering', () => {
  assert.equal(languageMatches('简英双语', 'zh-CN'), true)
  assert.equal(languageMatches('简英双语', 'en'), true)
  assert.equal(languageMatches('中文', 'zh-TW'), false)
  assert.equal(languageMatches('zho-Hant', 'zh-TW'), true)
  assert.equal(languageMatches('English', 'en'), true)
  assert.equal(languageMatches('语言未知', 'all'), true)
})
test('no preference can authorize an overwrite, skip and ask never make a request', () => {
  const plan = { replace: 'sample.srt', can_replace: true }
  assert.equal(initialChoice(plan, 'copy'), 'copy')
  assert.equal(initialChoice(plan, 'ask'), '')
  assert.equal(initialChoice(plan, 'skip'), 'skip')
  assert.equal(initialChoice(plan, 'replace'), 'copy')
  assert.equal(initialChoice({ replace: null }, 'ask'), 'copy')
  assert.equal(mayWrite(plan, 'skip', true), false)
  assert.equal(mayWrite(plan, '', false), false)
  assert.equal(mayWrite(plan, 'replace', false), false)
  assert.equal(mayWrite(plan, 'replace', true), true)
  assert.equal(mayWrite({ ...plan, can_replace: false }, 'replace', true), false)
  assert.equal(mayWrite({ ...plan, replace: null }, 'replace', true), false)
})
