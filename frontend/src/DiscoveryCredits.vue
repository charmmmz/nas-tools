<script setup lang="ts">
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { ChevronDown, ChevronLeft, ChevronRight } from '@lucide/vue'
import { allowed, imageUrl, request, type Film } from './api'
import type { Catalog } from './filmDetail'
import type { Credit, BrowseResult } from './discoverModel'
import Poster from './Poster.vue'
import Notice from './Notice.vue'
import ResourceModal from './ResourceModal.vue'
import InlineReveal from './InlineReveal.vue'
const props = defineProps<{ catalog: Catalog; tv: boolean; portraits: boolean }>()
const emit = defineEmits<{ related: [film: Film] }>()
const groups = computed(() => {
  const sources = [
    { title: props.tv ? '主创' : '导演', names: props.catalog.directors, role: 'creator' },
    { title: '主演', names: props.catalog.cast, role: 'actor' },
  ] as const
  return sources.map(group => ({
    title: group.title,
    members: (group.names || []).map(name => {
      const entry = props.catalog.people?.find(c => c.role === group.role && c.name === name)
      return {
        name, key: group.role + ':' + name,
        credit: allowed('探索') ? entry : undefined,
        image: imageUrl(entry?.image),
        caption: entry?.character || group.title,
        initials: name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase(),
      }
    }),
  })).filter(group => group.members.length)
})
const expanded = ref(false)
const failed = ref(new Set<string>())
const previewCount = 4
const people = computed(() => groups.value.flatMap(group => group.members))
const rows = computed(() => {
  const entries = people.value
  return entries.length > previewCount ? [entries.slice(0, previewCount), entries.slice(previewCount)] : [entries]
})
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
function lookup(credit: Credit) {
  page.value = 1
  kind.value = props.tv ? 'TV' : 'MOV'
  person.value = credit
}
function open(f: Film) {
  person.value = undefined
  emit('related', f)
}
</script>
<template>
  <div class="fd-section-head">
    <h3 class="fd-heading">主创与演员</h3>
    <button v-if="portraits && rows.length > 1" class="inline-toggle" :aria-expanded="expanded"
      @click="expanded = !expanded">
      {{ expanded ? '收起' : '全部 ' + people.length + ' 人' }}<ChevronDown />
    </button>
  </div>
  <template v-if="portraits">
    <InlineReveal v-for="(row, index) in rows" :key="index" :open="index === 0 || expanded">
      <div class="faces">
        <component v-for="entry in row" :key="entry.key" :is="entry.credit ? 'button' : 'div'"
          :aria-label="entry.credit ? '查看' + entry.name + '的作品' : undefined"
          @click="entry.credit && lookup(entry.credit)">
          <span aria-hidden="true" class="avatar">
            <img v-if="entry.image && !failed.has(entry.image)" :key="entry.image" :src="entry.image" alt=""
              loading="lazy" @error="failed.add(entry.image)" />
            <template v-else>{{ entry.initials }}</template>
          </span>
          <strong>{{ entry.name }}</strong>
          <small>{{ entry.caption }}</small>
        </component>
      </div>
    </InlineReveal>
  </template>
  <dl v-else class="fd-cast">
    <template v-for="group in groups" :key="group.title">
      <dt>{{ group.title }}</dt>
      <dd>
        <template v-for="(member, n) in group.members" :key="member.key">
          <template v-if="n">、</template>
          <button v-if="member.credit" :aria-label="'查看' + member.name + '的作品'"
            @click="lookup(member.credit)">{{ member.name }}</button>
          <template v-else>{{ member.name }}</template>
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
        loading-label="正在加载作品"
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
.faces {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  padding: 8px 0;
}
.faces > * {
  display: flex;
  align-items: center;
  justify-content: start;
  flex-direction: column;
  text-align: center;
  line-height: 1.35;
  gap: 3px;
  font-size: 13px;
  color: var(--ink);
}
.avatar {
  display: grid;
  place-items: center;
  width: clamp(52px, 10cqw, min(8dvh, 64px));
  aspect-ratio: 1;
  margin-bottom: 6px;
  border-radius: 50%;
  overflow: hidden;
  background: var(--wash);
  color: var(--quiet);
  font: 600 20px var(--latin), var(--serif);
}
.avatar img {
  width: 100%;
  height: 100%;
  min-height: 0;
  object-position: center 26%;
}
.faces strong { text-wrap: balance }
.faces button:hover strong { color: var(--signal) }
.faces small { font-size: 12px }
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
