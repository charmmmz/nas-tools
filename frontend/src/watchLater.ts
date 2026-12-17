import { computed, ref, type Ref } from 'vue'
import { useIsMutating, useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { allowed, request, session, type Film } from './api'
import { type WatchRequest, type WatchState } from './watchLaterModel'

export const canUseWatchLater = allowed('探索') && allowed('我的媒体库')
export const showWatchLater = (film: Film) =>
  canUseWatchLater && film.local && film.media_server === 'jellyfin'
const key = ['watch-later', session.scope] as const
export function useWatchLater(enabled?: Ref<boolean>) {
  const cache = useQueryClient()
  const error = ref('')
  const query = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => request<WatchState>('watch-later', signal),
    enabled: computed(() => canUseWatchLater && (enabled?.value ?? true)),
    staleTime: 20000,
    refetchOnWindowFocus: 'always',
    retry: false,
  })
  const writes = useIsMutating({ mutationKey: key })
  const mutation = useMutation({
    mutationKey: key,
    mutationFn: ({ change, revision }: { change: WatchRequest; revision: string }) =>
      request<WatchState>('watch-later', undefined, { ...change, revision }),
  })
  const state = computed(() =>
    query.error.value || !canUseWatchLater || enabled?.value === false ? undefined : query.data.value,
  )
  const sending = ref(false)
  const busy = computed(() => sending.value || !!writes.value || mutation.isPending.value)
  async function refresh() {
    error.value = ''
    await query.refetch()
  }
  async function submit(change: WatchRequest, revision: string) {
    if (busy.value) return
    error.value = ''
    if (!state.value || state.value.revision !== revision) {
      error.value = '观看账号已变更，请重新打开。'
      return
    }
    if (!state.value.enabled) {
      error.value = state.value.reason || '请先启用 Jellyfin 观看账号。'
      return
    }
    if (change.mode === 'plugin' && !state.value.available) {
      error.value = state.value.reason || '跨端待播暂不可用。'
      return
    }
    sending.value = true
    try {
      await cache.cancelQueries({ queryKey: key })
      const result = await mutation.mutateAsync({ change, revision })
      if (result.revision !== revision || state.value?.revision !== revision)
        throw Object.assign(new Error('观看账号已变更，请重新打开。'), { status: 409 })
      cache.setQueryData(key, result)
      if (
        change.action !== 'preference' &&
        (change.mode === 'local' || (change.action === 'add' && change.move_entry_id))
      )
        void cache.invalidateQueries({ queryKey: ['discover-settings'] })
      return result
    } catch (e) {
      error.value = (e as Error).message
      if ((e as { status?: number }).status === 409) {
        cache.removeQueries({ queryKey: ['watch-episodes', session.scope], type: 'inactive' })
        void cache.invalidateQueries({ queryKey: ['discover-settings'] })
        void cache.invalidateQueries({ queryKey: ['discover'] })
      }
      await query.refetch()
    } finally {
      sending.value = false
    }
  }
  return { state, busy, submit, error, refresh, loading: query.isFetching, readError: query.error }
}
