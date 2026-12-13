import { ref, onUnmounted } from 'vue'
import { useQueryClient } from '@tanstack/vue-query'
import { request, type Film, type Discovery } from './api'

export function useFeedback() {
  const cache = useQueryClient()
  const undoToken = ref('')
  const pending = ref(false)
  const notice = ref('')
  let timer: number
  function notify(message: string, token = '') {
    clearTimeout(timer)
    notice.value = message
    undoToken.value = token
    timer = window.setTimeout(
      () => {
        notice.value = ''
        undoToken.value = ''
      },
      token ? 10000 : 5000,
    )
  }
  onUnmounted(() => clearTimeout(timer))
  async function hide(film: Film, section: string) {
    if (pending.value) return false
    pending.value = true
    try {
      const result = await request<{ undo_token: string }>('discover/hide', undefined, {
        section,
        key: film.key,
      })
      await cache.cancelQueries({ queryKey: ['discover'] })
      cache.setQueryData<Discovery>(
        ['discover'],
        (data) =>
          data && {
            ...data,
            sections: data.sections.map((s) => ({ ...s, items: s.items.filter((i) => i.key !== film.key) })),
          },
      )
      notify('已从推荐中隐藏', result.undo_token)
      return true
    } catch (error) {
      notify((error as Error).message)
      return false
    } finally {
      pending.value = false
    }
  }
  async function undo() {
    if (!undoToken.value || pending.value) return
    pending.value = true
    try {
      await request('discover/undo', undefined, { token: undoToken.value })
      notify('已撤销隐藏')
      await cache.invalidateQueries({ queryKey: ['discover'] })
    } catch (error) {
      notify((error as Error).message)
    } finally {
      pending.value = false
    }
  }
  return { notice, undoToken, pending, hide, undo }
}
