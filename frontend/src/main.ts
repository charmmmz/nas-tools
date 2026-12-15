import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import { VueQueryPlugin } from '@tanstack/vue-query'
import App from './App.vue'
import { destinations, filmSearch, pages, resourceHistory, recentKey, recentPages } from './pages'
import { allowed, session } from './api'
import './style.css'
import './workspace.css'

try {
  const back = sessionStorage.getItem('row9:return')
  sessionStorage.removeItem('row9:return')
  if (back && !location.hash) {
    const { path, scope } = JSON.parse(back)
    const page = typeof path === 'string' ? path.split('?')[0] : ''
    if (
      scope === session.scope &&
      typeof path === 'string' &&
      (destinations.some((p) => p.path === page) ||
        (resourceHistory.visible && /^\/resources\/[A-Za-z0-9_-]+$/.test(page)))
    )
      history.replaceState(null, '', location.pathname + '#' + path)
  }
} catch {}
// Explicit hashes (including bookmarked pages) and account-checked session returns win.
const home = destinations.find((page) => page.path === '/' + session.home)
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    ...destinations.map(({ path, component }) => ({ path, component })),
    ...(resourceHistory.visible
      ? [{ path: '/resources/:id([A-Za-z0-9_-]+)', component: () => import('./ResourceList.vue') }]
      : []),
    { path: '/release', redirect: '/profile' },
    { path: '/', redirect: home?.path || pages[0].path },
    { path: '/:pathMatch(.*)*', component: () => import('./Unavailable.vue') },
  ],
  scrollBehavior: (to, from, saved) =>
    saved ||
    (from.path === to.path && to.path === '/activity' && to.query.tools === '1' && from.query.tools === '1'
      ? false
      : to.path === filmSearch.path && from.path === to.path && from.query.q === to.query.q
        ? false
        : { top: 0 }),
})

// Older bookmarks and accounts with only file permissions enter through the activity tools.
router.beforeEach((to) => {
  if (to.path !== '/activity' || to.query.tools !== '1' || !allowed('媒体整理')) return
  if (to.query.view === 'transfer' || !allowed('下载管理'))
    return { path: '/files', query: { tab: 'history', from: 'activity' } }
})

router.afterEach((to, from, failed) => {
  if (failed || from.path === to.path || !destinations.some((p) => p.path === from.path)) return
  try {
    const last = [
      from.path,
      ...recentPages()
        .map((p) => p.path)
        .filter((k) => k !== from.path && k !== to.path),
    ]
    sessionStorage.setItem(recentKey, JSON.stringify(last.slice(0, 4)))
  } catch {}
})

createApp(App)
  .use(router)
  .use(VueQueryPlugin, {
    queryClientConfig: {
      defaultOptions: {
        queries: { retry: false, staleTime: 60000, refetchOnWindowFocus: false },
        mutations: { retry: false, networkMode: 'always' },
      },
    },
  })
  .mount('#app')
