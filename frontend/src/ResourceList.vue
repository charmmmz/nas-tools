<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { ArrowLeft, ArrowUp, ArrowUpRight, ChevronDown, Download, RadioTower, Search } from '@lucide/vue'
import { classic, imageUrl, request } from './api'
import Notice from './Notice.vue'

type Resource = {
  id: number
  media: string
  episode: string
  site: string
  torrent_name: string
  spec_title: string
  respix: string
  size: string
  seeders: number | null
  video_encode: string
  reseffect: string
  audio_tags: string[]
  downloadvalue: number | null
}
type Results = {
  running: boolean
  failed?: boolean
  title?: string
  year?: string
  backdrop?: string
  items: Resource[]
}

const route = useRoute()
const id = computed(() => String(route.params.id))
const { data, error, isFetching, refetch } = useQuery({
  queryKey: ['resources', id],
  queryFn: ({ signal }) => request<Results>('searches/' + id.value, signal),
  refetchInterval: (query) => (!query.state.error && query.state.data?.running ? 2000 : false),
  staleTime: 0,
})
const keyword = ref('')
const site = ref('')
const quality = ref('')
const sort = ref('seeds')
const expanded = ref<number>()
const limit = ref(30)
const rows = computed(() => data.value?.items || [])
const sites = computed(() => [...new Set(rows.value.map((r) => r.site).filter(Boolean))])
const qualities = computed(() => [...new Set(rows.value.map((r) => r.respix).filter(Boolean))])
function metadata(row: Resource) {
  return [row.video_encode, row.reseffect, ...row.audio_tags].filter((v) => v && v !== '未标注')
}
// Allow a break after separators, keeping H.265 and 5.1 together.
function releaseParts(name: string) {
  return name.split(/(?<=\.)(?!\d(?:\.|-|$)|26[45](?:\.|-|$))/)
}
const matches = computed(() => {
  const words = keyword.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  const result = rows.value.filter((row) => {
    if (site.value && row.site !== site.value) return false
    if (quality.value && row.respix !== quality.value) return false
    if (!words.length) return true
    const text = [row.torrent_name, row.spec_title, row.site, row.media, row.episode, ...metadata(row)]
      .join(' ')
      .toLowerCase()
    return words.every((word) => text.includes(word))
  })
  if (sort.value === 'seeds') result.sort((a, b) => (b.seeders ?? -1) - (a.seeders ?? -1))
  return result
})
function clearFilters() {
  keyword.value = site.value = quality.value = ''
}
watch(id, clearFilters)
watch([id, keyword, site, quality, sort], () => {
  expanded.value = undefined
  limit.value = 30
})
const classicPath = computed(() => 'search?search_id=' + id.value)
</script>

<template>
  <section data-resource-list>
    <div class="headline">
      <img
        v-if="imageUrl(data?.backdrop)"
        :key="data?.backdrop"
        :src="imageUrl(data?.backdrop)"
        alt=""
        @error="($event.target as HTMLImageElement).hidden = true"
      />
      <RouterLink :to="{ path: '/resources', query: route.query }"><ArrowLeft />搜索历史</RouterLink>
      <h1>
        {{ data?.title || '资源搜索' }} <small>{{ data?.year }}</small>
      </h1>
      <div class="summary" role="status" v-if="rows.length">
        <RadioTower />{{ sites.length }} 个站点 <span>·</span> {{ rows.length }} 条资源
        <a :href="classic(classicPath)">原版结果 <ArrowUpRight /></a>
      </div>
    </div>
    <div class="controls" v-show="rows.length">
      <label class="find-release">
        <Search /><input
          type="search"
          v-model="keyword"
          aria-label="在结果中搜索"
          placeholder="筛选发布名、制作组…"
        />
      </label>
      <select v-model="site" aria-label="站点">
        <option value="">全部站点</option>
        <option v-for="option in sites" :key="option">{{ option }}</option>
      </select>
      <select v-model="quality" aria-label="画质">
        <option value="">全部画质</option>
        <option v-for="option in qualities" :key="option">{{ option }}</option>
      </select>
      <select v-model="sort" aria-label="排序方式">
        <option value="seeds">做种最多</option>
        <option value="original">原始顺序</option>
      </select>
      <resource-titles />
    </div>
    <p v-if="data?.running && !error" class="notice" role="status">
      <span class="loading"></span>正在检索站点…
    </p>
    <Notice
      v-else-if="!rows.length"
      :busy="isFetching"
      :error="error"
      :empty="data?.failed ? '搜索失败，请重新搜索' : '没有可用资源，或记录已过期'"
      @retry="refetch()"
    />
    <div v-else-if="!matches.length" class="notice" role="status">
      没有符合条件的资源<button class="link" @click="clearFilters">清除筛选</button>
    </div>
    <template v-else>
      <div class="grid columns">
        <span>
          <span data-title="release">种子发布名</span><span data-title="specs">资源规格 / 制作组</span>
          <span v-if="matches.length !== rows.length"> · {{ matches.length }} 条</span>
        </span>
        <span>站点</span><span class="metric">大小</span><span class="metric">做种</span>
      </div>
      <article v-for="row in matches.slice(0, limit)" :key="row.id">
        <div class="grid">
          <button
            class="identity"
            :aria-expanded="expanded === row.id"
            @click="expanded = expanded === row.id ? undefined : row.id"
          >
            <span v-if="row.media || row.episode" class="episode">{{ row.media }} {{ row.episode }}</span>
            <strong>
              <span data-title="release"
                ><template v-for="(part, i) in releaseParts(row.torrent_name)" :key="i"
                  ><wbr v-if="i" />{{ part }}</template
                ></span
              >
              <span data-title="specs">{{ row.spec_title }}</span>
              <ChevronDown />
            </strong>
            <span class="meta">
              <em
                v-if="row.downloadvalue != null && row.downloadvalue < 1"
                :class="{ free: row.downloadvalue === 0 }"
              >
                {{ row.downloadvalue === 0 ? '免费' : Math.round(row.downloadvalue * 100) + '%' }}
              </em>
              <span v-for="(part, index) in metadata(row)" :key="index">{{ part }}</span>
            </span>
          </button>
          <span class="site">{{ row.site || '未知站点' }}</span>
          <span class="metric">{{ row.size || '—' }}</span>
          <span class="metric seeds"><ArrowUp />{{ row.seeders ?? '—' }}</span>
          <a
            class="confirm-download"
            :href="classic(classicPath + '&pick=' + row.id)"
            :aria-label="'在原版确认下载 ' + row.torrent_name"
            title="在原版确认下载"
            ><Download
          /></a>
        </div>
        <div v-if="expanded === row.id" class="reveal">
          <template v-if="row.spec_title !== row.torrent_name">
            <span data-title="release">{{ row.spec_title }}</span>
            <span data-title="specs">{{ row.torrent_name }}</span>
          </template>
          <span v-else>暂无解析规格</span>
        </div>
      </article>
      <button class="more link" v-if="matches.length > limit" @click="limit += 30">
        显示更多 · 还有 {{ matches.length - limit }} 条 <ChevronDown />
      </button>
    </template>
  </section>
</template>

<style scoped>
section {
  --green: #377455;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}
:root[data-theme='dark'] section {
  --green: #98d5b0;
}
.headline {
  position: relative;
  isolation: isolate;
  padding: 0 0 24px;
  color: var(--quiet);
  font-size: 13px;
}
.headline img {
  position: absolute;
  inset: 0 0 0 auto;
  width: 68%;
  height: 100%;
  z-index: -1;
  object-position: 50% 40%;
  mask-image:
    linear-gradient(to right, transparent, black 60%, transparent),
    linear-gradient(to bottom, black 36%, transparent 98%);
  mask-composite: intersect;
}
h1 {
  font: 600 clamp(30px, 3.2vw, 48px) / 1.2 var(--serif);
  margin: 14px 0;
  color: var(--ink);
  overflow-wrap: anywhere;
  text-shadow: 0 0 16px var(--paper);
}
h1 small {
  font: 400 14px system-ui;
  color: var(--quiet);
}
.summary,
.controls,
.find-release,
.meta {
  display: flex;
  align-items: center;
  gap: 10px;
}
.summary {
  flex-wrap: wrap;
}
.summary > svg,
.seeds svg,
.free {
  color: var(--green);
}
.summary a {
  margin-left: 8px;
}
.controls {
  flex-wrap: wrap;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--line);
}
.find-release,
select {
  border-radius: 9px;
  padding: 0 11px;
  height: 38px;
  font-size: 13px;
  color: var(--ink);
}
.find-release {
  flex: 1 1 200px;
  max-width: 380px;
  background: var(--wash);
  color: var(--quiet);
}
.find-release:focus-within {
  outline: 2px solid var(--signal);
}
input {
  width: 100%;
  color: var(--ink);
  outline: none;
}
select {
  min-width: 0;
  max-width: 160px;
  background: var(--paper);
  border: 1px solid var(--line);
}
resource-titles {
  margin-left: auto;
}
.grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(96px, 12%) 86px 65px 40px;
  gap: 16px;
  align-items: center;
  padding: 13px 0;
}
.columns {
  padding: 9px 0;
  font-size: 12px;
  color: var(--quiet);
}
article,
.columns {
  border-bottom: 1px solid var(--line);
}
.identity {
  display: block;
  text-align: left;
  width: 100%;
  line-height: 1.5;
}
.identity:active {
  transform: none;
}
strong {
  display: inline-flex;
  align-items: baseline;
  max-width: 100%;
  font-weight: 600;
}
strong svg {
  width: 15px;
  height: 15px;
  color: var(--soft);
  align-self: flex-start;
  margin: 3px 0 0 6px;
}
[aria-expanded='true'] svg {
  transform: rotate(180deg);
}
.episode {
  display: block;
  color: var(--quiet);
  font-size: 12px;
  overflow-wrap: anywhere;
}
.meta {
  margin-top: 4px;
  font-size: 12px;
  gap: 2px 9px;
  flex-wrap: wrap;
  color: var(--quiet);
  overflow-wrap: anywhere;
}
.meta:empty {
  display: none;
}
.meta > span:not(:first-child)::before {
  content: '·';
  margin-right: 9px;
}
em {
  font-family: inherit;
  color: var(--signal);
  font-style: normal;
  font-weight: 550;
}
.site,
.metric {
  font-size: 13px;
  overflow-wrap: anywhere;
}
.site {
  color: var(--quiet);
}
.metric {
  text-align: right;
}
.seeds svg {
  width: 14px;
  height: 14px;
  vertical-align: middle;
}
.confirm-download {
  min-height: 40px;
  color: var(--quiet);
  border-radius: 9px;
}
.confirm-download:hover {
  color: var(--signal);
  background: var(--warm);
}
.identity:hover strong,
.headline a:hover {
  color: var(--signal);
}
.reveal {
  font: 13px/1.65 var(--mono);
  background: var(--wash);
  padding: 12px 16px;
  border-radius: 9px;
  margin-bottom: 14px;
  user-select: text;
}
.more {
  margin: 22px auto;
  display: flex;
}
@media (max-width: 800px) {
  .controls {
    gap: 8px;
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .find-release,
  resource-titles {
    grid-column: 1/-1;
    max-width: none;
    margin: 0;
  }
  select {
    padding: 0 4px;
    max-width: none;
  }
  .find-release,
  select {
    height: 42px;
  }
  input {
    font-size: 16px;
  }
  resource-titles {
    margin-top: 5px;
  }
  .headline {
    padding: 0 0 18px;
  }
  .headline img {
    width: 52%;
  }
  .summary {
    gap: 6px;
  }
  .grid {
    grid-template-columns: minmax(0, 1fr) auto auto 44px;
    gap: 7px 12px;
    padding: 16px 0;
  }
  .columns {
    display: none;
  }
  .identity {
    grid-column: 1/4;
  }
  .reveal {
    font-size: 12px;
  }
  .confirm-download {
    grid-column: 4;
    grid-row: 1/3;
    min-height: 44px;
  }
  .site,
  .metric {
    font-size: 12px;
  }
}
</style>
