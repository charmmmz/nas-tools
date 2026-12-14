<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { Search, Sun, Moon, Settings, SlidersHorizontal, ArrowLeft, X, ChevronRight, RotateCcw } from '@lucide/vue'
import { allowed, classic, type Film } from './api'
import { pages, resourceHistory, shortcuts } from './pages'
import { useActivityCount } from './data'
import { useFeedback } from './feedback'
import FilmDetail from './FilmDetail.vue'
import { provideFilmFeed } from './filmDetail'
import Palette from './Palette.vue'
import Viewing from './Viewing.vue'

const route = useRoute()
provideFilmFeed()
const filmPanel = ref<InstanceType<typeof FilmDetail>>()
const nav = ref<HTMLElement>()
const dialog = ref<HTMLDialogElement>()
const mode = ref(document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light')
const { data: activity } = useActivityCount()
const { notice, undoToken, pending, hide, undo } = useFeedback()
const panel = ref<'settings' | 'search' | 'detail'>()
const closing = ref(false)
const selected = ref<Film>()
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
watch(
  () => activity.value?.unread,
  () => nextTick(positionPill),
)
watch(active, () => {
  context.value = undefined
  close()
  nextTick(positionPill)
})
function show(type: 'settings' | 'search' | 'detail') {
  closing.value = false
  panel.value = type
  nextTick(() => {
    if (panel.value !== type) return
    if (!dialog.value?.open) dialog.value?.showModal()
    dialog.value
      ?.querySelector<HTMLElement>(type === 'search' ? 'input' : '.close')
      ?.focus({ preventScroll: true })
  })
}
function openFilm(film: Film, section = '') {
  selected.value = film
  origin.value = section
  show('detail')
}
async function close() {
  if (closing.value) return
  const el = dialog.value
  if (panel.value === 'detail' && el?.open) {
    // Keep the native backdrop, focus trap and film mounted through the exit.
    closing.value = true
    await nextTick()
    await Promise.allSettled(el.getAnimations().map((animation) => animation.finished))
    if (!closing.value || dialog.value !== el) return
  }
  el?.close()
  panel.value = undefined
  closing.value = false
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
            <sup
              v-if="page.path === '/activity' && activity?.unread"
              :aria-label="activity.unread + ' 条未读'"
              >{{ activity.unread > 99 ? '99+' : activity.unread }}</sup
            >
          </RouterLink>
        </template>
      </nav>
      <div class="tools" :class="{ 'lib-tools': active === '/library' }">
        <button class="find" @click="show('search')"><Search />搜索 <kbd>⌘ K</kbd></button>
        <span id="library-tools"></span>
        <button class="small" aria-label="切换明暗主题" @click="toggleTheme">
          <Sun v-if="mode === 'dark'" /><Moon v-else />
        </button>
        <button class="small" aria-label="管理与设置" @click="show('settings')"><Settings v-if="active==='/library'"/><SlidersHorizontal v-else /></button>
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
    :class="{ drawer: panel === 'detail', quick: panel === 'search', closing }"
    @cancel.prevent="panel === 'detail' ? filmPanel?.back() : close()"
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
    <FilmDetail
      v-else-if="panel === 'detail' && selected"
      ref="filmPanel"
      :key="selected.key"
      :film="selected"
      :dismissible="!!origin && allowed('探索')"
      :message="!undoToken ? notice : ''"
      :pending="pending"
      :start="
        route.path === '/following' && selected.type === 'TV'
          ? '季集'
          : route.path === '/library'
            ? '版本与文件'
            : route.path === '/activity'
              ? '任务记录'
              : '概览'
      "
      @close="close"
      @dismiss="dismissFilm"
    />
    <div v-else-if="panel === 'settings'" class="sheet">
      <div class="close-row">
        <span></span><button class="small close" aria-label="关闭" @click="close"><X /></button>
      </div>
      <div class="sheet-content">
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
