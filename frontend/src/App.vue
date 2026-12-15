<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted, onUnmounted, onErrorCaptured } from 'vue'
import { useRoute } from 'vue-router'
import { Search, Sun, Moon, ArrowLeft, RotateCcw, CloudOff, LockKeyhole } from '@lucide/vue'
import { allowed, session, type Film } from './api'
import { pages } from './pages'
import { useActivityCount } from './data'
import { useFeedback } from './feedback'
import FilmDetail from './FilmDetail.vue'
import { provideFilmFeed } from './filmDetail'
import Palette from './Palette.vue'
import { appearance, applyAppearance, setTheme } from './appearance'
import { provideQueue } from './queue'
import DownloadFloat from './DownloadFloat.vue'

const route = useRoute()
provideFilmFeed()
const { open: queueOpen } = provideQueue()
const filmPanel = ref<InstanceType<typeof FilmDetail>>()
const nav = ref<HTMLElement>()
const dialog = ref<HTMLDialogElement>()
const mode = computed(() => (appearance.dark ? 'dark' : 'light'))
const online = ref(navigator.onLine)
const expired = ref(false)
const serviceError = ref('')
const broken = ref(false)
function showError(event: Event) {
  serviceError.value = (event as CustomEvent).detail?.write
    ? '操作结果未确认，请先核对任务状态。'
    : '服务暂时不可用。'
}
onErrorCaptured((error) => {
  console.error(error)
  broken.value = true
  return false
})
function reloadPage() {
  window.location.reload()
}
function network() {
  online.value = navigator.onLine
}
function expire() {
  if (expired.value) return
  try {
    const path = location.hash.slice(1)
    sessionStorage.setItem('row9:return', JSON.stringify({ scope: session.scope, path }))
  } catch {}
  expired.value = true
  queueOpen.value = false
  close()
}
const system = matchMedia('(prefers-color-scheme:dark)')
applyAppearance()
const { data: activity } = useActivityCount()
const { notice, undoToken, pending, hide, undo } = useFeedback()
const panel = ref<'search' | 'detail'>()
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
  broken.value = false
  serviceError.value = ''
  context.value = undefined
  close()
  nextTick(positionPill)
})
function show(type: 'search' | 'detail') {
  queueOpen.value = false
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
  setTheme(mode.value === 'dark' ? 'light' : 'dark')
}
function keys(e: KeyboardEvent) {
  if (
    expired.value ||
    e.isComposing ||
    e.defaultPrevented ||
    document.querySelector('dialog[open]:not(.quick):not(.drawer)')
  )
    return
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    if (panel.value === 'search') close()
    else if (!panel.value) show('search')
  }
}
onMounted(() => {
  document.addEventListener('keydown', keys)
  window.addEventListener('online', network)
  window.addEventListener('offline', network)
  window.addEventListener('row9:expired', expire)
  window.addEventListener('row9:server-error', showError)
  system.addEventListener('change', applyAppearance)
  observer.observe(nav.value!)
  positionPill()
})
onUnmounted(() => {
  observer.disconnect()
  document.removeEventListener('keydown', keys)
  window.removeEventListener('online', network)
  window.removeEventListener('offline', network)
  window.removeEventListener('row9:expired', expire)
  window.removeEventListener('row9:server-error', showError)
  system.removeEventListener('change', applyAppearance)
})
</script>

<template>
  <section class="r9-state r9-expired" v-if="expired">
    <LockKeyhole aria-hidden="true"/>
    <h1>登录已过期</h1>
    <p>用同一账号重新登录，可返回刚才的页面。</p>
    <a class="primary" href="/?next=ui/">重新登录</a>
  </section>
  <template v-else>
    <header class="mast">
      <div class="frame mast-inner">
        <RouterLink class="brand" :to="pages[0].path" aria-label="Row 9 首页">
          <img :src="`/static/img/row9/wordmark-${mode}.webp`" width="672" height="204" alt="Row 9" />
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
          <DownloadFloat v-if="allowed('下载管理')" />
          <button class="small" aria-label="切换明暗主题" @click="toggleTheme">
            <Sun v-if="mode === 'dark'" /><Moon v-else />
          </button>
          <RouterLink
            class="small r9-account"
            to="/profile"
            :aria-label="'个人中心 · ' + session.username"
            title="个人中心"
            >{{ session.username?.slice(0, 1).toUpperCase() || '我' }}</RouterLink
          >
        </div>
      </div>
    </header>
    <main class="frame">
      <div class="r9-offline" role="status" v-if="!online">
        <CloudOff />网络已断开，修改暂时无法提交。
        <button class="link" @click="network">重新检查</button>
      </div>
      <div class="r9-offline" role="alert" v-else-if="serviceError">
        500 · {{ serviceError }}
        <button class="link" @click="reloadPage">重新载入</button>
        <button class="link" @click="serviceError = ''">关闭</button>
      </div>
      <section class="r9-state" v-if="broken">
        <h1>页面暂时无法显示</h1>
        <button class="primary" @click="reloadPage">重新载入</button>
        <a href="/" class="link">返回原版</a>
      </section>
      <RouterView v-else v-slot="{ Component }">
        <Transition name="page" mode="out-in">
          <component :is="Component" @details="openFilm" @select="context = $event" />
        </Transition>
      </RouterView>
    </main>
    <footer class="frame">
      <span>Row 9 <i></i> 新版体验</span><a href="/"><ArrowLeft /> 返回原版</a>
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
      :aria-label="panel === 'detail' ? '影片详情' : panel === 'search' ? '搜索与命令' : ''"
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
    </dialog>
  </template>
</template>
