<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { ArrowRight, ChevronLeft, ChevronRight, SlidersHorizontal } from '@lucide/vue'
import {
  allowed,
  badge,
  request,
  serverName,
  subtitle,
  title,
  type Film,
  type Discovery,
} from './api'
import { homeRows, lineupView, progressItems, withEpisodes } from './discoverModel'
import DiscoverLineup from './DiscoverLineup.vue'
import { useDiscoverySettings } from './discoverySettings'
import DiscoveryCustomize from './DiscoveryCustomize.vue'
import DiscoverBrowse from './DiscoverBrowse.vue'
import Poster from './Poster.vue'
import PosterShelf from './PosterShelf.vue'
import Art from './Art.vue'
import Notice from './Notice.vue'

const emit = defineEmits<{ details: [film: Film, section: string]; select: [film?: Film] }>()
const props = defineProps<{ preview?: boolean }>()
const route = useRoute(),
  router = useRouter()
const tabs = { today: '今日', ranking: '榜单', upcoming: '即将上映', sources: '来源' }
const tab = computed(() =>
  !props.preview && Object.hasOwn(tabs, String(route.query.tab)) ? String(route.query.tab) : 'today',
)
const custom = computed(() => !props.preview && route.query.customize === '1')
const mode = computed(() => (props.preview ? undefined : route.query.list))
const home = computed(() => tab.value === 'today' && !custom.value)
const fullLineup = computed(() => home.value && mode.value === 'top_picks')
const {
  settings,
  layout,
  busy,
  change,
  message,
  toggle,
  saved,
  refreshing,
  error: prefError,
  retry,
} = useDiscoverySettings()
watch(mode, () => { if (mode.value === 'saved') retry({ cancelRefetch: false }) }, { immediate: true })
const { data, isPending, error, refetch, isFetching } = useQuery({
  queryKey: ['discover'],
  queryFn: ({ signal }) => request<Discovery>('discover', signal),
  enabled: computed(() => home.value || custom.value),
})
const wantsEpisodes = computed(
  () =>
    !!data.value?.personalized &&
    !!settings.value?.revision &&
    (custom.value ||
      (home.value &&
        (mode.value === 'continue' || (!mode.value && !layout.value.hidden.includes('continue'))))),
)
const episodes = useQuery({
  enabled: wantsEpisodes,
  queryKey: computed(() => ['discover-episodes', settings.value?.revision] as const),
  queryFn: ({ signal, queryKey }) =>
    request<{ items: Film[] }>('discover/episodes?revision=' + encodeURIComponent(queryKey[1] || ''), signal),
  retry: false,
  staleTime: 30000,
  refetchOnWindowFocus: true,
})
const sections = computed(() =>
  withEpisodes(
    (data.value?.sections ?? []).filter((s) => s.items.length > 0),
    wantsEpisodes.value ? episodes.data.value?.items || [] : [],
  ),
)
const main = computed(() => sections.value.find((s) => s.id === 'top_picks'))
const shelves = computed(() => fullLineup.value ? [] : homeRows(sections.value, settings.value))
const available = computed(() =>
  homeRows(sections.value, settings.value && { ...settings.value, layout: { ...layout.value, hidden: [] } }),
)
const activeList = computed(() => available.value.find((s) => s.id === mode.value))
const queue = computed(() => settings.value?.queue || [])
const listItems = computed(() =>
  mode.value === 'continue'
    ? progressItems(sections.value.find((s) => s.id === 'continue')?.items || [], settings.value)
    : activeList.value?.items || [],
)
const resumeHidden = computed(() => Object.keys(settings.value?.removed || {}).length > 0)
const homeSelection = ref<string>()
const fullSelection = ref<string>()
watch(fullLineup, (full) => {
  if (full) fullSelection.value = homeSelection.value
})
const lineup = computed(() => lineupView(
  main.value?.items ?? [],
  fullLineup.value ? fullSelection.value : homeSelection.value,
  fullLineup.value,
))
const current = computed(() => lineup.value.current)
function selectPick(film: Film) {
  if (fullLineup.value) fullSelection.value = film.key
  else homeSelection.value = film.key
}
const detailFor = (f: Film, id: string) =>
  emit('details', f, ['saved', 'browse', 'continue'].includes(id) ? '' : id)
const closeList = () => router.replace({ path: '/discover' })
function remaining(film: Film) {
  if (queue.value.includes(film)) return '个人清单 · 手动加入'
  if (film.episode) return film.episode
  const minutes =
    film.runtime_minutes && film.progress_percent
      ? Math.ceil((film.runtime_minutes * (100 - film.progress_percent)) / 100)
      : 0
  return minutes ? '剩余 ' + minutes + ' 分钟' : badge(film)
}
watch([current, home, mode], () => emit('select', home.value && (!mode.value || fullLineup.value) ? current.value : undefined), {
  immediate: true,
})
function keys(e: KeyboardEvent) {
  if (
    e.isComposing ||
    e.defaultPrevented ||
    e.metaKey ||
    e.ctrlKey ||
    e.altKey ||
    document.querySelector('dialog[open]')
  )
    return
  if (e.key === 'Escape' && (mode.value || custom.value)) {
    e.preventDefault()
    closeList()
    return
  }
}
onMounted(() => {
  if (!props.preview) document.addEventListener('keydown', keys)
})
onUnmounted(() => document.removeEventListener('keydown', keys))
</script>
<template>
  <div class="r9-discover" :data-density="layout.density" :inert="preview">
    <DiscoveryCustomize v-if="custom" :rows="shelves" :available="available" @done="closeList" />
    <template v-else-if="mode === 'festival' || mode === 'continue' || mode === 'saved'">
      <button class="link" @click="closeList"><ChevronLeft />返回发现</button>
      <div class="db-heading">
        <h1>{{ mode === 'festival' ? '本周影展' : mode === 'saved' ? '我的收藏' : '继续观看' }}</h1>
        <button
          v-if="mode === 'continue' && resumeHidden"
          class="link"
          :disabled="busy"
          @click="change('restore')"
        >
          恢复已移除的记录
        </button>
      </div>
      <p v-if="mode === 'festival'" class="db-note">
        从片库推荐中选取至少三部同类型影片，每周轮换。{{ activeList?.subtitle }}
      </p>
      <template v-if="mode === 'continue'">
        <template v-if="queue.length">
          <h2>个人清单</h2>
          <p class="db-note">从片库手动加入。移出清单不会改变 Jellyfin 观看记录。</p>
          <div class="db-listing" v-for="f in queue" :key="'queue:' + f.key">
            <button @click="detailFor(f, 'continue')">
              <Poster :src="f.image" /><span
                >{{ title(f)
                }}<small>{{
                  [f.year, f.type === 'TV' ? '剧集' : '电影'].filter(Boolean).join(' · ')
                }}</small></span
              ><ChevronRight />
            </button>
            <button class="link" :disabled="busy" @click="change('dequeue', { key: f.key })">移出清单</button>
          </div>
          <h2>播放记录</h2>
        </template>
        <p class="db-note">仅显示绑定账号的续播记录。移除后保留播放进度，下次进度变化时重新显示。</p>
        <p
          v-if="queue.length && !listItems.length && !isFetching && !episodes.isFetching.value"
          class="db-note"
        >
          暂无播放记录
        </p>
      </template>
      <p v-if="mode === 'continue' && episodes.error.value" class="error" role="alert">
        {{ episodes.error.value.message }} <button class="link" @click="episodes.refetch()">重试</button>
      </p>
      <p v-if="mode === 'saved' && settings?.favorites_error" role="alert" class="error">
        {{ settings.favorites_error }} <button class="link" @click="retry()">重试</button>
      </p>
      <p v-if="message" role="alert" class="error">{{ message }}</p>
      <div v-for="(f, n) of listItems" :key="f.key" class="db-listing">
        <button @click="detailFor(f, String(mode))">
          <em v-if="mode === 'festival'">{{ n + 1 }}</em>
          <Poster :src="f.image" />
          <span
            >{{ title(f)
            }}<small>{{
              [f.year, mode === 'continue' ? remaining(f) : subtitle(f), f.pending ? '待入库同步' : ''].filter(Boolean).join(' · ')
            }}</small></span
          >
          <ChevronRight />
        </button>
        <button
          v-if="mode === 'continue'"
          class="link"
          :disabled="busy"
          @click="change('remove', { key: f.key, progress: f.progress_percent || 0 })"
        >
          移除
        </button>
        <button v-if="mode === 'saved'" class="link" :disabled="busy || refreshing || !!settings?.favorites_error" @click="toggle(f)">取消收藏</button>
      </div>
      <Notice
        :loading-label="mode === 'saved' ? '正在加载收藏' : mode === 'continue' ? '正在加载继续观看' : '正在获取片单'"
        v-if="!activeList && !(mode === 'saved' && settings?.favorites_error)"
        :busy="isFetching || (mode === 'saved' && refreshing) || (mode === 'continue' && episodes.isFetching.value)"
        :error="mode === 'saved' ? prefError : error"
        :empty="mode === 'saved' ? '暂无收藏' : '暂无内容'"
        @retry="
          () => {
            refetch()
            retry()
            if (wantsEpisodes) episodes.refetch()
          }
        "
      />
    </template>
    <template v-else>
      <button v-if="fullLineup" class="link" @click="closeList"><ChevronLeft />返回发现</button>
      <div v-else class="db-heading">
        <h1>发现</h1>
        <RouterLink class="db-edit" to="/discover?customize=1"><SlidersHorizontal />定制首页</RouterLink>
      </div>
      <div v-if="!fullLineup" class="db-tabs" aria-label="发现栏目">
        <RouterLink
          v-for="(label, k) of tabs"
          :key="k"
          :to="{ path: '/discover', query: k === 'today' ? {} : { tab: k } }"
          :class="{ chosen: tab === k }"
          >{{ label }}</RouterLink
        >
      </div>
      <DiscoverBrowse
        v-if="!home"
        :tab="tab"
        @select="emit('select', $event)"
        @details="detailFor($event, 'browse')"
      />
      <template v-else>
        <p v-if="prefError" class="error" role="alert">
          未能读取首页设置 <button class="link" @click="retry()">重试</button>
        </p>
        <p v-if="settings?.favorites_error" class="error" role="alert">
          {{ settings.favorites_error }} <button class="link" @click="retry()">重试</button>
        </p>
        <p v-if="message" class="error" role="alert">{{ message }}</p>
        <DiscoverLineup
          v-if="main && current"
          :section="main"
          :lineup="lineup"
          :full="fullLineup"
          :preview="preview"
          :saved="saved(current)"
          :busy="!settings || busy || refreshing || !!settings.favorites_error"
          @select="selectPick"
          @details="detailFor(current, main.id)"
          @save="toggle(current)"
        />
        <Notice
          loading-label="正在加载推荐"
          v-if="!current && (!shelves.length || error)"
          :busy="isPending || isFetching"
          :error="error"
          :empty="fullLineup ? '暂无推荐影片' : '暂无可展示的推荐，请查看榜单或调整首页栏目。'"
          @retry="refetch()"
        />
        <template v-for="row of shelves" :key="row.id">
          <section class="recents" v-if="row.id === 'continue'">
            <div class="block-title">
              <h2>
                {{ row.title }} <small>{{ serverName(row.items[0]) }}</small>
              </h2>
              <RouterLink class="link" to="/discover?list=continue">管理 <ChevronRight /></RouterLink>
            </div>
            <div class="db-resume">
              <button v-for="f in row.items.slice(0, 3)" :key="f.key" @click="detailFor(f, row.id)">
                <Poster :src="f.image" />
                <span
                  ><strong>{{ title(f) }}</strong
                  ><small>{{ remaining(f) }}</small
                  ><progress
                    v-if="f.progress_percent"
                    :value="f.progress_percent"
                    max="100"
                    :aria-label="title(f) + ' 的观看进度'"
                  ></progress
                ></span>
                <ChevronRight />
              </button>
            </div>
          </section>
          <section class="recents" v-else-if="row.id === 'festival'">
            <div class="block-title">
              <h2>{{ row.title }}</h2>
              <small>取自个人片库</small>
            </div>
            <RouterLink to="/discover?list=festival" class="db-special">
              <Art :item="row.items[0]" :key="row.items[0].key" />
              <span
                ><strong>{{ row.subtitle }}</strong
                ><small>片库 · {{ row.items.length }} 部</small></span
              >
              <span>展开片单 <ArrowRight /></span>
            </RouterLink>
          </section>
          <PosterShelf v-else :section="row" @details="detailFor($event, row.id)">
            <RouterLink v-if="row.id === 'trending'" to="/discover?tab=ranking" class="link"
              >完整榜单 <ChevronRight
            /></RouterLink>
            <RouterLink v-else-if="row.id === 'recent' && allowed('我的媒体库')" to="/library" class="link"
              >全部 <ChevronRight
            /></RouterLink>
            <RouterLink v-else-if="row.id === 'saved'" to="/discover?list=saved" class="link"
              >管理 <ChevronRight
            /></RouterLink>
          </PosterShelf>
        </template>
      </template>
    </template>
  </div>
</template>
<style src="./discover.css"></style>
