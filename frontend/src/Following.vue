<script setup lang="ts">
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { ChevronRight, ArrowUpRight } from '@lucide/vue'
import { classic, request, type Subscription } from './api'
import Notice from './Notice.vue'
import Poster from './Poster.vue'

defineEmits<{ details: [film: Subscription] }>()
const { data, error, isFetching, refetch } = useQuery({
  queryKey: ['following'],
  queryFn: ({ signal }) => request<{ items: Subscription[] }>('following', signal),
})
const groups = computed(() =>
  ['TV', 'MOV']
    .map((type) => ({
      kind: type,
      items: (data.value?.items || []).filter((x) => x.type === type),
    }))
    .filter((g) => g.items.length),
)
const states: Record<string, string> = { D: '队列中', S: '正在搜索', R: '正在订阅', F: '已完成' }
function state(item: Subscription) {
  return [item.season === 'S00' ? '' : item.season, states[item.state] || '订阅记录']
    .filter(Boolean)
    .join(' · ')
}
function episodes(item: Subscription) {
  if (item.lack == null || !item.total || +item.lack < 0 || +item.lack > +item.total) return ''
  return +item.total - item.lack + ' / ' + item.total + ' 集'
}
</script>
<template>
  <section class="inner">
    <div class="kicker">我的订阅 <span></span> {{ data?.items.length ?? 0 }} 部</div>
    <h1>追更</h1>
    <div class="bar">
      <a class="link" :href="classic('rss_calendar')">订阅日历 <ArrowUpRight /></a>
      <a class="link" :href="classic('movie_rss')">电影订阅 <ArrowUpRight /></a>
      <a class="link" :href="classic('tv_rss')">剧集订阅 <ArrowUpRight /></a>
    </div>
    <Notice
      v-if="!groups.length"
      :busy="isFetching"
      :error="error"
      empty="还没有正在追踪的影片"
      @retry="refetch()"
    />
    <div v-else class="timeline">
      <div v-for="group in groups" :key="group.kind" class="cluster">
        <h3>{{ group.kind === 'TV' ? '剧集' : '电影' }}</h3>
        <div class="schedules">
          <button
            v-for="item of group.items"
            :key="item.key"
            class="schedule"
            @click="
              $emit('details', { ...item, reason: [state(item), episodes(item)].filter(Boolean).join(' · ') })
            "
          >
            <Poster :src="item.image" /><span
              ><strong>{{ item.title }}</strong
              ><em>{{ [item.year, episodes(item)].filter(Boolean).join(' · ') }}</em></span
            >
            <small>{{ state(item) }}</small
            ><ChevronRight />
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
