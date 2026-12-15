import { reactive } from 'vue'
import { session } from './api'

export type Mode = 'auto' | 'light' | 'dark'
const prefix = 'row9:' + session.scope + ':'
function read(key: string) {
  try {
    return localStorage.getItem(prefix + key)
  } catch {
    return null
  }
}
const saved = read('theme')
export const appearance = reactive({
  theme: (saved === 'dark' || saved === 'light' ? saved : 'auto') as Mode,
  dark: false,
  reduce: read('reduce') === '1',
})
export function applyAppearance() {
  appearance.dark =
    appearance.theme === 'dark' ||
    (appearance.theme === 'auto' && matchMedia('(prefers-color-scheme:dark)').matches)
  document.documentElement.dataset.theme = appearance.dark ? 'dark' : 'light'
  document.documentElement.classList.toggle('row9-reduce', appearance.reduce)
}
export function setTheme(theme: Mode) {
  appearance.theme = theme
  applyAppearance()
  try {
    localStorage.setItem(prefix + 'theme', theme)
  } catch {}
}
export function motion() {
  appearance.reduce = !appearance.reduce
  applyAppearance()
  try {
    localStorage.setItem(prefix + 'reduce', appearance.reduce ? '1' : '0')
  } catch {}
}
