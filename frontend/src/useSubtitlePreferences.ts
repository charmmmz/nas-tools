import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { request, session } from './api'
import type { SubtitleDefaults } from './subtitleChoices'

export const path = 'library/subtitle-preferences'
export function useSubtitlePreferences() {
  const key = ['subtitle-preferences', session.scope]
  const cache = useQueryClient()
  const query = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => request<SubtitleDefaults>(path, signal),
    retry: false,
    staleTime: 60000,
    refetchOnWindowFocus: true,
  })
  async function save(draft: SubtitleDefaults) {
    await cache.cancelQueries({ queryKey: key })
    const value = await request<SubtitleDefaults>(path, undefined, { ...draft })
    cache.setQueryData(key, value)
    return value
  }
  return { preferences: query.data, pending: query.isPending, error: query.error, retry: query.refetch, save }
}
