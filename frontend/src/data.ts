import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { allowed, request, type UnknownFile } from './api'

export function useUnknown() {
  const cache = useQueryClient()
  return useQuery({
    queryKey: ['unknown'],
    queryFn: async ({ signal }) => {
      const data = await request<{ items: UnknownFile[] }>('unknown', signal)
      cache.setQueryData(['unknownCount'], { count: data.items.length })
      return data
    },
    enabled: allowed('媒体整理'),
    refetchOnWindowFocus: true,
    staleTime: 15000,
  })
}

export function useUnknownCount() {
  return useQuery({
    queryKey: ['unknownCount'],
    queryFn: ({ signal }) => request<{ count: number }>('unknown/count', signal),
    enabled: allowed('媒体整理'),
    refetchOnWindowFocus: true,
    staleTime: 30000,
  })
}
