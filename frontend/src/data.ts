import { useQuery } from '@tanstack/vue-query'
import { allowed, request, type UnknownFile } from './api'

export function useUnknown() {
  return useQuery({
    queryKey: ['unknown'],
    queryFn: ({ signal }) => request<{ items: UnknownFile[] }>('unknown', signal),
    enabled: allowed('媒体整理'),
    refetchOnWindowFocus: true,
    staleTime: 15000,
  })
}

export function useActivityCount() {
  return useQuery({
    queryKey: ['activityCount'],
    queryFn: ({ signal }) => request<{ unread: number }>('activity?count=1', signal),
    enabled: allowed('下载管理') || allowed('媒体整理') || allowed('订阅管理'),
    refetchInterval: 30000,
    refetchOnWindowFocus: true,
    staleTime: 10000,
  })
}
