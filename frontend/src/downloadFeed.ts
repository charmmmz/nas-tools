import { ref, watch, onMounted, onUnmounted, shallowReactive } from 'vue'
import { allowed, request, type Download, type Feed } from './api'

export function useDownloadFeed(enabled: () => boolean, media = false) {
  const tasks = shallowReactive(new Map<string, Download>())
  const failure = ref<Error | null>(null)
  const waiting = ref(true)
  const controlError = ref('')
  const submitted = shallowReactive(new Map<string, { state: string; time: number }>())
  let cursor = ''
  let timer: number
  let controller: AbortController | undefined
  function stop() {
    controller?.abort()
    clearTimeout(timer)
  }
  async function refresh() {
    stop()
    if (!enabled()) {
      if (!media) return
      cursor = ''
      tasks.clear()
      failure.value = null
      waiting.value = true
      controlError.value = ''
      return
    }
    if (!allowed('下载管理') || document.hidden) return
    const { signal } = (controller = new AbortController())
    try {
      const feed = await request<Feed>(
        'downloads?cursor=' + encodeURIComponent(cursor) + (media ? '&media=1' : ''),
        signal,
      )
      if (signal.aborted) return
      if (feed.reset) tasks.clear()
      for (const id of feed.removed) tasks.delete(id)
      for (const task of feed.changed) tasks.set(task.id, task)
      for (const [id, status] of submitted) {
        const row = tasks.get(id)
        if (!row || row.state !== status.state) submitted.delete(id)
        else if (Date.now() - status.time > 12000) {
          controlError.value = '下载器尚未确认状态，请稍后重试'
          submitted.delete(id)
        }
      }
      cursor = feed.cursor
      failure.value = null
    } catch (e) {
      if (!signal.aborted) failure.value = e as Error
    } finally {
      if (!signal.aborted) {
        waiting.value = false
        timer = window.setTimeout(refresh, failure.value ? 5000 : 2000)
      }
    }
  }
  async function control(task: Download) {
    if (submitted.has(task.id)) return
    controlError.value = ''
    submitted.set(task.id, { state: task.state, time: Date.now() })
    try {
      await request('downloads/control', undefined, {
        id: task.id,
        name: task.name,
        operation: task.state === 'Stoped' ? 'resume' : 'pause',
      })
    } catch (e) {
      submitted.delete(task.id)
      controlError.value = (e as Error).message
    }
  }

  watch(enabled, refresh)
  onMounted(() => {
    refresh()
    document.addEventListener('visibilitychange', refresh)
  })
  onUnmounted(() => {
    stop()
    document.removeEventListener('visibilitychange', refresh)
  })
  return { tasks, submitted, waiting, failure, controlError, refresh, control }
}
