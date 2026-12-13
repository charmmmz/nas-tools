<script setup lang="ts">
import { ref, computed, watch, onUnmounted } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { Grid2X2, List, ChevronRight, ArrowLeft, ArrowRight, Search } from '@lucide/vue'
import { type Film, type Library, request, title } from './api'
import Poster from './Poster.vue'
import Notice from './Notice.vue'

defineEmits<{ details: [film: Film] }>()
const types = { all: '全部', movie: '电影', series: '剧集' }
const kind = ref('all'),
  input = ref(''),
  keyword = ref(''),
  page = ref(1),
  grid = ref(true)
let timer: number
watch(input, (v) => {
  clearTimeout(timer)
  timer = window.setTimeout(() => {
    keyword.value = v.trim()
    page.value = 1
  }, 240)
})
onUnmounted(() => clearTimeout(timer))
function selectKind(id: string) {
  kind.value = id
  page.value = 1
}
function move(n: number) {
  page.value = n
  window.scrollTo({ top: 0 })
}
const params = computed(() =>
  new URLSearchParams({ type: kind.value, q: keyword.value, page: String(page.value) }).toString(),
)
const { data, error, isFetching, refetch } = useQuery({
  queryKey: ['library', params],
  queryFn: ({ signal }) => request<Library>('library?' + params.value, signal),
})
</script>
<template>
  <section class="inner">
    <div class="kicker">同步馆藏 <span></span> {{ data?.server }} {{ data?.total ?? '' }}</div>
    <h1>片库</h1>
    <div class="bar">
      <div class="tabs">
        <button v-for="(name, id) in types" :key="id" :aria-pressed="kind === id" @click="selectKind(id)">
          {{ name }}
        </button>
      </div>
      <label class="library-filter"
        ><Search /><input type="search" v-model="input" placeholder="搜索片库" maxlength="120"
      /></label>
      <button class="small" :aria-label="grid ? '列表视图' : '海报视图'" @click="grid = !grid">
        <List v-if="grid" /><Grid2X2 v-else />
      </button>
    </div>
    <Notice
      v-if="!data?.items.length"
      :busy="isFetching"
      :error="error"
      :empty="keyword ? '没有找到匹配的影片' : '暂无同步条目'"
      @retry="refetch()"
    />
    <div v-else :class="grid ? 'shelf' : 'rows'">
      <button v-for="item in data.items" :key="item.key" class="tile" @click="$emit('details', item)">
        <span class="cover"><Poster :src="item.image" /></span>
        <span
          ><strong>{{ title(item) }}</strong
          ><small>{{ [item.year, item.reason].filter(Boolean).join(' · ') }}</small></span
        >
        <ChevronRight v-if="!grid" />
      </button>
    </div>
    <div v-if="data && (data.pages > 1 || page > 1)" class="pager">
      <button class="small" :disabled="page <= 1" aria-label="上一页" @click="move(page - 1)">
        <ArrowLeft />
      </button>
      {{ page }} / {{ data.pages }}
      <button class="small" :disabled="page >= data.pages" aria-label="下一页" @click="move(page + 1)">
        <ArrowRight />
      </button>
    </div>
  </section>
</template>
