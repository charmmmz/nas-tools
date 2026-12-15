export type Mode = 'auto' | 'light' | 'dark'
export type AppearanceSettings = {
  theme: Mode
  compact: boolean
  reduce: boolean
  lightPreset: number
  darkPreset: number
}
export const defaults: AppearanceSettings = {
  theme: 'auto',
  compact: false,
  reduce: false,
  lightPreset: 0,
  darkPreset: 0,
}
const keys = Object.keys(defaults) as (keyof AppearanceSettings)[]

export function createAppearanceStore(scope: string, storage: Pick<Storage, 'getItem' | 'setItem'>) {
  const prefix = 'row9:' + scope + ':'
  const read = (key: string) => {
    try {
      return storage.getItem(prefix + key)
    } catch {
      return null
    }
  }
  const selected = (key: string) => {
    const raw = read(key)
    return raw === '1' || raw === '2' ? Number(raw) : 0
  }
  const theme = read('theme')
  const initial: AppearanceSettings = {
    theme: theme === 'light' || theme === 'dark' ? theme : 'auto',
    compact: read('compact') === '1',
    reduce: read('reduce') === '1',
    lightPreset: selected('lightPreset'),
    darkPreset: selected('darkPreset'),
  }
  let snapshot: AppearanceSettings | undefined
  function save(state: AppearanceSettings) {
    if (snapshot) return
    for (const key of keys) {
      const value = state[key]
      try {
        storage.setItem(prefix + key, typeof value === 'boolean' ? (value ? '1' : '0') : String(value))
      } catch {}
    }
  }
  function begin(state: AppearanceSettings) {
    snapshot ??= { ...state }
  }
  function finish(state: AppearanceSettings, apply: boolean) {
    if (!snapshot) return
    if (!apply) Object.assign(state, snapshot)
    snapshot = undefined
    if (apply) save(state)
  }
  return { initial, begin, finish, save }
}
