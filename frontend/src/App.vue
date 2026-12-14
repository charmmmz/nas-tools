<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Search,
  Sun,
  Moon,
  SlidersHorizontal,
  ArrowLeft,
  ArrowUpRight,
  X,
  ChevronRight,
  ThumbsDown,
  Check,
  RotateCcw,
} from '@lucide/vue'
import {
  allowed,
  classic,
  detailLink,
  facts,
  playLink,
  request,
  serverName,
  subtitle,
  title,
  type Film,
} from './api'
import { pages, resourceHistory, shortcuts } from './pages'
import { useUnknownCount } from './data'
import { useFeedback } from './feedback'
import Art from './Art.vue'
import Palette from './Palette.vue'
import Viewing from './Viewing.vue'

const route = useRoute()
const router = useRouter()
const searching = ref(false)
const searchError = ref('')
const nav = ref<HTMLElement>()
const dialog = ref<HTMLDialogElement>()
const mode = ref(document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light')
const { data: unknown } = useUnknownCount()
const { notice, undoToken, pending, hide, undo } = useFeedback()
const panel = ref<'settings' | 'search' | 'detail'>()
const selected = ref<Film>()
const canSearch = computed(
  () => resourceHistory.visible && /^(DB:)?[1-9]\d{0,15}$/.test(String(selected.value?.tmdbid)),
)
const origin = ref('')
const context = ref<Film>()
const active = computed(() => route.path)
const observer = new ResizeObserver(positionPill)
function positionPill() {
  const el = nav.value
  const current = el?.querySelector<HTMLElement>('[aria-current="page"]')
  if (!el) return
  if (!current) {
    el.style.setProperty('--pill-width', '0px')
    return
  }
  el.style.setProperty('--pill-x', current.offsetLeft + 'px')
  el.style.setProperty('--pill-width', current.offsetWidth + 'px')
}
watch(active, () => {
  context.value = undefined
  close()
  nextTick(positionPill)
})
function show(type: 'settings' | 'search' | 'detail') {
  panel.value = type
  nextTick(() => {
    if (!dialog.value?.open) dialog.value?.showModal()
    dialog.value
      ?.querySelector<HTMLElement>(type === 'search' ? 'input' : '.close')
      ?.focus({ preventScroll: true })
  })
}
function openFilm(film: Film, section = '') {
  searchError.value = ''
  selected.value = film
  origin.value = section
  show('detail')
}
async function findResources(film: Film) {
  if (searching.value) return
  searching.value = true
  searchError.value = ''
  try {
    const { search_id } = await request<{ search_id: string }>('searches', undefined, {
      title: title(film),
      id: String(film.tmdbid),
      type: film.type || 'MOV',
    })
    if (panel.value === 'detail' && selected.value === film) {
      await router.push('/resources/' + search_id)
    }
  } catch (error) {
    if (selected.value === film) searchError.value = (error as Error).message
  } finally {
    searching.value = false
  }
}
function close() {
  dialog.value?.close()
  panel.value = undefined
}
async function dismissFilm() {
  if (!selected.value) return
  if (await hide(selected.value, origin.value)) close()
}
function toggleTheme() {
  mode.value = mode.value === 'dark' ? 'light' : 'dark'
  document.documentElement.dataset.theme = mode.value
  try {
    localStorage.setItem('nastool-ui-mode', mode.value)
  } catch {}
}
function keys(e: KeyboardEvent) {
  if (e.isComposing || e.defaultPrevented) return
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    if (panel.value === 'search') close()
    else if (!panel.value) show('search')
  }
}
onMounted(() => {
  document.addEventListener('keydown', keys)
  observer.observe(nav.value!)
  positionPill()
})
onUnmounted(() => {
  observer.disconnect()
  document.removeEventListener('keydown', keys)
})
</script>

<template>
  <header class="mast">
    <div class="frame mast-inner">
      <RouterLink class="brand" :to="pages[0].path" aria-label="NAStool 首页">
        <svg class="mark" width="33" height="32" viewBox="0 0 36 32" fill="currentColor" aria-hidden="true">
          <path d="M0 28 10 4h6L6 28zM10 28 20 4h6L16 28zM20 28 30 4h6L26 28z" /></svg
        >NAStool
      </RouterLink>
      <nav ref="nav" aria-label="主导航">
        <template v-for="(page, n) in pages" :key="page.path">
          <button
            v-if="n === Math.floor(pages.length / 2)"
            class="phone-search"
            aria-label="搜索与命令"
            @click="show('search')"
          >
            <Search />
          </button>
          <RouterLink :to="page.path">
            <component :is="page.icon" />{{ page.name }}
            <sup v-if="page.path === '/activity' && unknown?.count">{{
              unknown.count > 99 ? '99+' : unknown.count
            }}</sup>
          </RouterLink>
        </template>
      </nav>
      <div class="tools">
        <button class="find" @click="show('search')"><Search />搜索 <kbd>⌘ K</kbd></button>
        <button class="small" aria-label="切换明暗主题" @click="toggleTheme">
          <Sun v-if="mode === 'dark'" /><Moon v-else />
        </button>
        <button class="small" aria-label="管理与设置" @click="show('settings')"><SlidersHorizontal /></button>
      </div>
    </div>
  </header>
  <main class="frame">
    <RouterView v-slot="{ Component }">
      <Transition name="page" mode="out-in">
        <component :is="Component" @details="openFilm" @select="context = $event" />
      </Transition>
    </RouterView>
  </main>
  <footer class="frame">
    <span>NAStool <i></i> 新版体验</span><a href="/"><ArrowLeft /> 返回原版</a>
  </footer>
  <Transition name="toast">
    <div v-if="notice" role="status" class="toast">
      {{ notice }}
      <button v-if="undoToken" :disabled="pending" @click="undo"><RotateCcw />撤销</button>
    </div>
  </Transition>
  <dialog
    ref="dialog"
    :class="{ drawer: panel === 'detail', quick: panel === 'search' }"
    @cancel.prevent="close"
    @click.self="close"
    :aria-label="panel === 'detail' ? '影片详情' : panel === 'search' ? '搜索与命令' : '管理与设置'"
  >
    <Palette
      v-if="panel === 'search'"
      :context="context"
      @close="close"
      @details="openFilm"
      @theme="toggleTheme"
    />
    <div v-else-if="panel" class="sheet">
      <div class="close-row">
        <span></span><button class="small close" aria-label="关闭" @click="close"><X /></button>
      </div>
      <template v-if="panel === 'detail' && selected">
        <div class="detail-art"><Art :item="selected" :key="selected.key" /></div>
        <div class="sheet-content">
          <div class="kicker">
            {{ selected.type === 'TV' ? '剧集' : '电影' }}<span></span
            >{{ selected.reason || (selected.local ? '已入库' : '影片资料') }}
          </div>
          <h2>{{ title(selected) }}</h2>
          <em class="english" v-if="subtitle(selected)">{{ subtitle(selected) }}</em>
          <div class="facts">
            <span v-for="fact in facts(selected)" :key="fact">{{ fact }}</span>
            <span v-if="selected.rating?.display"
              >{{ selected.rating.label }} {{ selected.rating.display }}</span
            >
          </div>
          <p v-if="selected.overview">{{ selected.overview }}</p>
          <div class="actions">
            <button v-if="canSearch" class="primary" :disabled="searching" @click="findResources(selected)">
              <Search />{{ searching ? '正在提交…' : '查找资源' }}
            </button>
            <a
              v-if="playLink(selected)"
              class="primary"
              :href="playLink(selected)"
              target="_blank"
              rel="noopener noreferrer"
              >在 {{ serverName(selected) }} 中打开 <ArrowUpRight
            /></a>
            <a v-if="detailLink(selected)" class="alternate" :href="detailLink(selected)"
              >完整资料 <ArrowUpRight
            /></a>
          </div>
          <p role="alert" v-if="searchError">{{ searchError }}</p>
          <button v-if="origin && allowed('探索')" class="spec" :disabled="pending" @click="dismissFilm">
            <ThumbsDown /> 不感兴趣
          </button>
          <p role="alert" v-if="notice && !undoToken">{{ notice }}</p>
        </div>
      </template>
      <div v-else class="sheet-content">
        <div class="kicker">NAStool</div>
        <h2>管理与设置</h2>
        <Viewing />
        <RouterLink v-if="resourceHistory.visible" class="spec" :to="resourceHistory.path" @click="close">
          搜索历史<ChevronRight />
        </RouterLink>
        <p>管理工具沿用原版页面。</p>
        <a v-for="[, name, path] in shortcuts" :key="path" :href="classic(path)" class="spec"
          >{{ name }}<ChevronRight
        /></a>
        <a href="/" class="spec"><ArrowLeft /> 返回原版</a>
      </div>
    </div>
  </dialog>
</template>
