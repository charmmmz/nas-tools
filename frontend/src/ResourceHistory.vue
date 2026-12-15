<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import {
  ArrowLeft,
  ArrowRight,
  ChevronRight,
  RefreshCw,
  Search as Magnifier,
  Trash2,
  Layers,
  X,
} from '@lucide/vue'
import { allowed, request } from './api'
import ResourceModal from './ResourceModal.vue'
import Notice from './Notice.vue'

type Search = {
  search_id: string
  title: string
  keyword?: string
  search_time: string
  torrent_count: number
  site_count: number
}
type History = { page: number; pages: number; items: Search[]; indexer: string }
const route = useRoute(),
  router = useRouter(),
  cache = useQueryClient()
const word = ref(''),
  busy = ref(false),
  message = ref(''),
  remove = ref<Search>()
const input = ref<HTMLInputElement>()
let disposed = false
onUnmounted(() => (disposed = true))
watch(
  () => route.query.q,
  (q) => {
    word.value = typeof q === 'string' ? q.slice(0, 250) : ''
  },
  { immediate: true },
)
const page = computed(() => Math.max(1, Number(route.query.page) || 1))
const { data, error, isFetching, refetch } = useQuery({
  queryKey: ['searches', page],
  queryFn: ({ signal, queryKey }) => request<History>('searches?page=' + queryKey[1], signal),
  staleTime: 0,
})
async function submit(item?: Search) {
  if (busy.value || (!item && !word.value.trim())) return
  busy.value = true
  message.value = ''
  try {
    const result = await request<{ search_id: string }>(
      item ? 'searches/' + item.search_id + '/repeat' : 'searches/release',
      undefined,
      item ? {} : { keyword: word.value.trim() },
    )
    if (!disposed)
      await router.push({ path: '/resources/' + result.search_id, query: { page: String(page.value) } })
  } catch (e) {
    message.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
async function deleteRecord() {
  if (!remove.value || busy.value) return
  const id = remove.value.search_id
  busy.value = true
  message.value = ''
  try {
    await request('searches/' + id + '/delete', undefined, {})
    cache.removeQueries({ queryKey: ['resources', id] })
    await Promise.all([
      cache.invalidateQueries({ queryKey: ['upgrades'] }),
      cache.invalidateQueries({ queryKey: ['searches'] }),
    ])
    if (!disposed && data.value && data.value.page < page.value)
      await router.replace({ query: { page: String(data.value.page) } })
    remove.value = undefined
  } catch (e) {
    message.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <section class="inner search-archive">
    <div class="kicker">{{ data?.indexer || '索引器' }} · 按发布名查找</div>
    <div class="archive-head">
      <h1>资源搜索</h1>
      <RouterLink v-if="allowed('我的媒体库')" class="link" to="/upgrade"><Layers />版本升级</RouterLink>
    </div>
    <form class="release-search" @submit.prevent="submit()">
      <Magnifier />
      <input
        ref="input"
        type="text"
        aria-label="按发布名查找"
        autocomplete="off"
        maxlength="250"
        placeholder="输入片名、季集或完整发布名"
        v-model="word"
      />
      <button
        type="button"
        v-if="word"
        aria-label="清除"
        @click="() => { word = ''; input?.focus() }"
      >
        <X />
      </button>
      <button class="go" :disabled="!word.trim() || busy">{{ busy ? '提交中…' : '搜索' }}</button>
    </form>
    <p role="alert" v-if="message && !remove">{{ message }}</p>
    <div class="archive-head">
      <h2>搜索历史</h2>
      <small>仅自己可见</small>
    </div>
    <Notice
      v-if="!data?.items.length"
      :busy="isFetching"
      :error="error"
      empty="还没有搜索记录"
      @retry="refetch()"
    />
    <template v-else>
      <article v-for="search in data.items" :key="search.search_id" class="spec">
        <RouterLink :to="{ path: '/resources/' + search.search_id, query: { page: String(data.page) } }">
          <span>
            <strong>{{ search.keyword || search.title }}</strong>
            <small
              >{{ search.search_time }} · {{ search.site_count }} 个站点 ·
              {{ search.torrent_count }} 条资源</small
            >
          </span>
          <ChevronRight />
        </RouterLink>
        <button
          class="small"
          :aria-label="'重新搜索 ' + search.title"
          title="重新搜索"
          :disabled="busy"
          @click="submit(search)"
        >
          <RefreshCw />
        </button>
        <button
          class="small"
          :aria-label="'删除记录 ' + search.title"
          title="删除记录"
          :disabled="busy"
          @click="() => { message = ''; remove = search }"
        >
          <Trash2 />
        </button>
      </article>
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
    <ResourceModal v-if="remove" title="删除这条搜索记录？" @close="!busy && (remove = undefined)">
      <strong class="archive-name">{{ remove.keyword || remove.title }}</strong>
      <p>本次搜索的 {{ remove.torrent_count }} 条资源结果也会删除。下载任务和文件不受影响。</p>
      <p role="alert" v-if="message">{{ message }}</p>
      <div class="archive-head">
        <button class="link" :disabled="busy" @click="remove = undefined">取消</button>
        <button class="primary" :disabled="busy" @click="deleteRecord">确认删除</button>
      </div>
    </ResourceModal>
  </section>
</template>
<style scoped>
.archive-head,
.release-search,
.spec a {
  display: flex;
  align-items: center;
  gap: 12px;
  justify-content: space-between;
}
.archive-head {
  flex-wrap: wrap;
  margin-bottom: 14px;
}
h2 {
  font-size: 24px;
}
.release-search {
  border-radius: 14px;
  background: var(--wash);
  padding: 5px 16px;
  color: var(--quiet);
  margin: 20px 0 40px;
}
.release-search:focus-within {
  outline: 2px solid var(--signal);
}
.release-search input {
  flex: 1;
  min-width: 0;
  font: inherit;
  font-size: 16px;
  color: var(--ink);
  outline: none;
}
.release-search button {
  min-height: 44px;
}
.release-search .go,
.error,
[role='alert'] {
  color: var(--signal);
}
.release-search :disabled,
.spec :disabled {
  opacity: 0.55;
}
.spec {
  display: flex;
  align-items: center;
  gap: 3px;
  padding-block: 12px;
}
.spec a {
  flex: 1;
  min-width: 0;
  text-align: left;
}
.spec a:hover,
.spec button:hover {
  color: var(--signal);
}
.spec button {
  color: var(--quiet);
}
.archive-name {
  overflow-wrap: anywhere;
}
p {
  font-size: 14px;
  color: var(--quiet);
  margin-block: 18px;
}
.archive-head .primary {
  background: #ae331c;
  color: #fff;
}
.archive-head .link {
  min-height: 44px;
}
@media (max-width: 600px) {
  .archive-head h1 {
    font-size: 29px;
  }
  .spec a > svg {
    display: none;
  }
  .release-search {
    gap: 7px;
    padding-inline: 10px;
  }
  .spec button {
    width: 40px;
  }
}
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
