<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { ArrowLeft, ArrowRight, ArrowUpRight, ChevronRight } from '@lucide/vue'
import { classic, request } from './api'
import Notice from './Notice.vue'

type Search = {
  search_id: string
  title: string
  search_time: string
  torrent_count: number
  site_count: number
}
type History = { page: number; pages: number; items: Search[] }
const route = useRoute()
const page = computed(() => Math.max(1, Number(route.query.page) || 1))
const { data, error, isFetching, refetch } = useQuery({
  queryKey: ['searches', page],
  queryFn: ({ signal }) => request<History>('searches?page=' + page.value, signal),
  staleTime: 0,
})
</script>
<template>
  <section class="inner">
    <div class="kicker">资源搜索</div>
    <h1>搜索历史</h1>
    <div class="bar">
      <a class="link" :href="classic('search?page=' + page)">在原版管理记录 <ArrowUpRight /></a>
    </div>
    <Notice
      v-if="!data?.items.length"
      :busy="isFetching"
      :error="error"
      empty="暂无记录。在影片详情中选择「查找资源」即可开始。"
      @retry="refetch()"
    />
    <template v-else>
      <RouterLink
        v-for="search in data.items"
        :key="search.search_id"
        class="spec"
        :to="{ path: '/resources/' + search.search_id, query: route.query }"
      >
        <span>
          <strong>{{ search.title }}</strong>
          <small
            >{{ search.search_time }} · {{ search.site_count }} 个站点 ·
            {{ search.torrent_count }} 条资源</small
          >
        </span>
        <ChevronRight />
      </RouterLink>
      <div class="pager" v-if="data.pages > 1">
        <RouterLink
          v-if="data.page > 1"
          class="small"
          aria-label="上一页"
          :to="{ query: { page: data.page - 1 } }"
        >
          <ArrowLeft />
        </RouterLink>
        {{ data.page }} / {{ data.pages }}
        <RouterLink
          v-if="data.page < data.pages"
          class="small"
          aria-label="下一页"
          :to="{ query: { page: data.page + 1 } }"
        >
          <ArrowRight />
        </RouterLink>
      </div>
    </template>
  </section>
</template>
<style scoped>
.spec span {
  min-width: 0;
  overflow-wrap: anywhere;
}
small {
  display: block;
  margin-top: 4px;
  font-weight: 400;
}
</style>
