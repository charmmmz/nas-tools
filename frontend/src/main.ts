import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import { VueQueryPlugin } from '@tanstack/vue-query'
import App from './App.vue'
import { destinations, filmSearch, pages, resourceHistory, recentKey, recentPages } from './pages'
import { session } from './api'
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
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    ...destinations.map(({ path, component }) => ({ path, component })),
    ...(resourceHistory.visible
      ? [{ path: '/resources/:id([A-Za-z0-9_-]+)', component: () => import('./ResourceList.vue') }]
      : []),
    { path: '/', redirect: pages[0].path },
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
