import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import { VueQueryPlugin } from '@tanstack/vue-query'
import App from './App.vue'
import { pages } from './pages'
import './style.css'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    ...pages.map(({ path, component }) => ({ path, component })),
    { path: '/:pathMatch(.*)*', redirect: pages[0].path },
  ],
  scrollBehavior: (_to, _from, saved) => saved || { top: 0 },
})

createApp(App)
  .use(router)
  .use(VueQueryPlugin, {
    queryClientConfig: {
      defaultOptions: { queries: { retry: false, staleTime: 60000, refetchOnWindowFocus: false } },
    },
  })
  .mount('#app')
