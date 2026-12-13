<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { FileCheck2 } from '@lucide/vue'
import { request } from './api'
import Notice from './Notice.vue'
type Transfer = {
  id: number
  title: string
  year?: string
  episode?: string
  filename?: string
  mode?: string
  date: string
}
const { data, isFetching, error, refetch } = useQuery({
  queryKey: ['history'],
  queryFn: ({ signal }) => request<{ items: Transfer[] }>('history', signal),
  staleTime: 0,
  refetchOnWindowFocus: true,
})
</script>
<template>
  <Notice
    v-if="!data?.items.length || error"
    :busy="isFetching"
    :error="error"
    empty="还没有整理记录"
    @retry="refetch()"
  />
  <article v-for="item in data?.items" :key="item.id" class="activity recent-transfer">
    <FileCheck2 />
    <span>
      <strong>{{ [item.title || '未命名', item.year, item.episode].filter(Boolean).join(' · ') }}</strong>
      <small>{{ item.filename }}</small>
    </span>
    <small>{{ [item.mode, item.date].filter(Boolean).join(' · ') }}</small>
  </article>
</template>
