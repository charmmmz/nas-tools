<script setup lang="ts">
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { ChevronLeft, ChevronRight } from '@lucide/vue'
import { allowed, request, type Film } from './api'
import type { Catalog } from './filmDetail'
import type { Credit, BrowseResult } from './discoverModel'
import Poster from './Poster.vue'
import Notice from './Notice.vue'
import ResourceModal from './ResourceModal.vue'
const props = defineProps<{ catalog: Catalog & { people?: Credit[] }; tv: boolean }>()
const emit = defineEmits<{ related: [film: Film] }>()
const groups = computed(() =>
  [
    { title: props.tv ? '主创' : '导演', names: props.catalog.directors, role: 'creator' },
    { title: '主演', names: props.catalog.cast, role: 'actor' },
  ].filter((group) => group.names?.length),
)
const person = ref<Credit>()
const kind = ref(props.tv ? 'TV' : 'MOV')
const page = ref(1)
const { data, error, isFetching, refetch } = useQuery({
  enabled: computed(() => !!person.value && allowed('探索')),
  queryKey: computed(() => ['discover-person', person.value?.id, kind.value, page.value] as const),
  queryFn: ({ queryKey, signal }) =>
    request<Pick<BrowseResult, 'items' | 'more'>>(
      'discover/people/' + queryKey[1] + '?kind=' + queryKey[2] + '&page=' + queryKey[3],
      signal,
    ),
  staleTime: 300000,
})
function credit(name: string, role: string) {
  return allowed('探索') ? props.catalog.people?.find((c) => c.role === role && c.name === name) : undefined
}
function lookup(name: string, role: string) {
  page.value = 1
  kind.value = props.tv ? 'TV' : 'MOV'
  person.value = credit(name, role)
}
function open(f: Film) {
  person.value = undefined
  emit('related', f)
}
</script>
<template>
  <dl class="fd-cast">
    <template v-for="group in groups" :key="group.role">
      <dt>{{ group.title }}</dt>
      <dd>
        <template v-for="(name, n) in group.names" :key="n"
          ><template v-if="n">、</template>
          <button
            v-if="credit(name, group.role)"
            :aria-label="'查看' + name + '的作品'"
            @click="lookup(name, group.role)"
          >
            {{ name }}
          </button>
          <template v-else>{{ name }}</template>
        </template>
      </dd>
    </template>
  </dl>
  <ResourceModal v-if="person" :title="person.name" @close="person = undefined">
    <div class="works">
      <div role="group" aria-label="作品类型">
        <button
          v-for="(label, k) in { MOV: '电影', TV: '剧集' }"
          :key="k"
          :aria-pressed="kind === k"
          @click="() => { kind = k; page = 1 }"
        >
          {{ label }}
        </button>
      </div>
      <Notice
        v-if="!data?.items.length"
        :busy="isFetching"
        :error="error"
        empty="暂无相关作品"
        @retry="refetch()"
      />
      <button v-for="f of data?.items" :key="f.key" class="work" @click="open(f)">
        <Poster :src="f.image" />
        <span
          >{{ f.title }}<small>{{ [f.year, f.role].filter(Boolean).join(' · ') }}</small></span
        ><ChevronRight />
      </button>
      <div v-if="page > 1 || data?.more" class="pager">
        <button class="small" :disabled="page === 1" aria-label="上一页" @click="page--">
          <ChevronLeft />
        </button>
        第 {{ page }} 页
        <button class="small" :disabled="!data?.more" aria-label="下一页" @click="page++">
          <ChevronRight />
        </button>
      </div>
    </div>
  </ResourceModal>
</template>
<style scoped>
.fd-cast button {
  display: inline;
  max-width: 100%;
  overflow-wrap: anywhere;
  border-bottom: 1px dotted var(--soft);
}
.fd-cast button:hover,
.work:hover {
  color: var(--signal);
}
.works {
  width: min(450px, 100%);
}
.works [role='group'] button {
  min-height: 40px;
  border-radius: 24px;
  padding: 0 22px;
}
.works [aria-pressed='true'] {
  color: var(--paper);
  background: var(--ink);
}
.work {
  width: 100%;
  padding: 12px 0;
  text-align: left;
  gap: 14px;
  border-bottom: 1px solid var(--line);
}
.work span:not(.placeholder) {
  flex: 1;
  overflow-wrap: anywhere;
}
.work small {
  display: block;
  color: var(--quiet);
  margin-top: 3px;
}
.work :is(img, .placeholder) {
  flex: none;
  width: 42px;
  height: 63px;
  border-radius: 6px;
}
</style>
