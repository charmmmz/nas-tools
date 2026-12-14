import { onUnmounted, shallowReactive, watchEffect, type Directive } from 'vue'
import { request, type Download } from './api'

interface Display {
  id: string
  name: string
  title?: string
  image?: string
}

// Progress stays usable if recognition or poster fetching is slow or unavailable.
export function useDownloadDisplay(tasks: ReadonlyMap<string, Download>) {
  const details = shallowReactive(new Map<string, Display>())
  watchEffect(() => {
    for (const [id, detail] of details) if (tasks.get(id)?.name !== detail.name) details.delete(id)
  })
  const visible = new Set<string>()
  const controller = new AbortController()
  let loading = false
  let timer: number

  function schedule() {
    if (!loading && !controller.signal.aborted && !document.hidden) {
      clearTimeout(timer)
      timer = window.setTimeout(load, 80)
    }
  }
  async function load() {
    if (loading || document.hidden) return
    const ids = Array.from(visible)
      .filter((id) => tasks.has(id) && !details.has(id))
      .slice(0, 12)
    if (!ids.length) return
    loading = true
    try {
      const { result } = await request<{ result: Display[] }>('downloads/display', controller.signal, { ids })
      for (const detail of result) {
        if (tasks.get(detail.id)?.name === detail.name) details.set(detail.id, detail)
      }
      // Some tasks have no resolvable title. Avoid a busy loop while the row stays visible.
      for (const id of ids) if (!details.has(id)) visible.delete(id)
    } catch {
      for (const id of ids) visible.delete(id)
    } finally {
      loading = false
      schedule()
    }
  }
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        const id = (entry.target as HTMLElement).dataset.task!
        if (entry.isIntersecting) visible.add(id)
        else visible.delete(id)
      }
      schedule()
    },
    { rootMargin: '150px' },
  )
  const vDisplay: Directive<HTMLElement, string> = {
    mounted(el) {
      observer.observe(el)
    },
    updated(el, { value, oldValue }) {
      if (value !== oldValue) {
        const id = el.dataset.task!
        details.delete(id)
        schedule()
      }
    },
    unmounted(el) {
      observer.unobserve(el)
      visible.delete(el.dataset.task!)
    },
  }
  document.addEventListener('visibilitychange', schedule)
  onUnmounted(() => {
    clearTimeout(timer)
    observer.disconnect()
    controller.abort()
    document.removeEventListener('visibilitychange', schedule)
  })
  return { vDisplay, details }
}
