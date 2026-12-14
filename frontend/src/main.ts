import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import { VueQueryPlugin } from '@tanstack/vue-query'
import App from './App.vue'
import { destinations, filmSearch, pages, resourceHistory } from './pages'
import './style.css'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    ...destinations.map(({ path, component }) => ({ path, component })),
    ...(resourceHistory.visible
      ? [{ path: '/resources/:id([A-Za-z0-9_-]+)', component: () => import('./ResourceList.vue') }]
      : []),
    { path: '/:pathMatch(.*)*', redirect: pages[0].path },
  ],
  scrollBehavior: (to, from, saved) =>
    saved ||
    (to.path === filmSearch.path && from.path === to.path && from.query.q === to.query.q
      ? false
      : { top: 0 }),
})

createApp(App)
  .use(router)
  .use(VueQueryPlugin, {
    queryClientConfig: {
      defaultOptions: { queries: { retry: false, staleTime: 60000, refetchOnWindowFocus: false } },
    },
  })
  .mount('#app')
