import { ref, watch } from 'vue'
import { session } from './api'

// Keep presentation separate from route filters and server-side collection settings.
export function useFilmLayout(section: string, initialList = true) {
  const key = 'row9:' + session.scope + ':layout:' + section
  const list = ref(initialList)
  try {
    const saved = localStorage.getItem(key)
    if (saved === 'rows' || saved === 'cards') list.value = saved === 'rows'
  } catch {}
  watch(list, rows => {
    try { localStorage.setItem(key, rows ? 'rows' : 'cards') } catch {}
  })
  return list
}
