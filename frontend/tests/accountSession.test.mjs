import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { setImmediate } from 'node:timers/promises'
import { runInNewContext } from 'node:vm'

const script = readFileSync(new URL('../../web/static/js/account-session.js', import.meta.url), 'utf8')

test('a change during a session check schedules one fresh check', async () => {
  const window = new EventTarget()
  const document = Object.assign(new EventTarget(), {
    currentScript: { dataset: { version: 'original' } },
    querySelector: () => true,
  })
  let resolveFirst
  const first = new Promise((resolve) => { resolveFirst = resolve })
  let checks = 0
  let expired = 0
  window.setInterval = () => {}
  window.addEventListener('row9:expired', () => expired++)
  runInNewContext(script, {
    document, window, Event,
    fetch: () => ++checks === 1 ? first : Promise.resolve({ status: 401 }),
  })
  window.dispatchEvent(new Event('focus'))
  window.dispatchEvent(new Event('online'))
  document.dispatchEvent(new Event('visibilitychange'))
  assert.equal(checks, 1)
  resolveFirst({ ok: true, status: 200, json: async () => ({ version: 'original' }) })
  await setImmediate()
  assert.equal(checks, 2)
  assert.equal(expired, 1)
})
