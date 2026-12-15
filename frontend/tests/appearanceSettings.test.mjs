import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createAppearanceStore, defaults } from '../src/appearanceSettings.ts'

test('preview cancellation and reset keep the logged-in account and unrelated options isolated', () => {
  const values = new Map([
    ['row9:one:home', 'library'],
    ['row9:two:theme', 'light'],
  ])
  const storage = {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
  }
  const store = createAppearanceStore('one', storage)
  const state = { ...store.initial }
  assert.deepEqual(state, defaults)
  const chosen = { theme: 'dark', darkPreset: 2, lightPreset: 1, compact: true, reduce: true }
  Object.assign(state, chosen)
  store.save(state)
  store.begin(state)
  Object.assign(state, defaults)
  store.save(state)
  assert.deepEqual(createAppearanceStore('one', storage).initial, chosen)
  store.finish(state, false)
  assert.deepEqual(state, chosen)
  assert.deepEqual(createAppearanceStore('one', storage).initial, chosen)
  store.begin(state)
  Object.assign(state, defaults)
  store.finish(state, true)
  store.finish(state, false)
  assert.deepEqual(createAppearanceStore('one', storage).initial, defaults)
  assert.equal(values.get('row9:one:home'), 'library')
  assert.equal(createAppearanceStore('two', storage).initial.theme, 'light')
})
test('out-of-range swatches and unavailable storage are safe', () => {
  const store = createAppearanceStore('one', {
    getItem: () => '-20',
    setItem: () => {
      throw Error('storage disabled')
    },
  })
  assert.deepEqual(store.initial, defaults)
  assert.doesNotThrow(() => store.save(store.initial))
})
