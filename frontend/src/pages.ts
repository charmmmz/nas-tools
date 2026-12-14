import { CalendarDays, Compass, History, Inbox, LibraryBig, Search } from '@lucide/vue'
import { allowed, session } from './api'
import type { Component } from 'vue'

export const resourceHistory = {
  name: '搜索历史',
  path: '/resources',
  icon: History,
  visible: allowed('资源搜索'),
  component: () => import('./ResourceHistory.vue'),
}

type Page = {
  name: string
  path: string
  icon: Component
  visible: boolean
  component: () => Promise<{ default: Component }>
}
export const pages: Page[] = [
  {
    name: '发现',
    path: '/discover',
    icon: Compass,
    visible: allowed('探索'),
    component: () => import('./Discover.vue'),
  },
  {
    name: '追更',
    path: '/following',
    icon: CalendarDays,
    visible: allowed('订阅管理'),
    component: () => import('./Following.vue'),
  },
  {
    name: '片库',
    path: '/library',
    icon: LibraryBig,
    visible: allowed('我的媒体库'),
    component: () => import('./Library.vue'),
  },
  {
    name: '动态',
    path: '/activity',
    icon: Inbox,
    visible: allowed('下载管理') || allowed('媒体整理') || allowed('订阅管理'),
    component: () => import('./Activity.vue'),
  },
].filter((item) => item.visible)

// Search-only accounts still need a landing page.
if (!pages.length && resourceHistory.visible) pages.push(resourceHistory)
export const filmSearch = {
  name: '影视搜索',
  path: '/search',
  icon: Search,
  visible: allowed('资源搜索'),
  component: () => import('./FilmSearch.vue'),
}
export const destinations = [
  ...pages,
  ...[filmSearch, resourceHistory].filter((p) => p.visible && !pages.includes(p)),
]

export const shortcuts = [
  ['探索', '榜单推荐', 'ranking?tab=ranking'],
  ['订阅管理', '订阅日历', 'rss_calendar'],
  ['下载管理', '正在下载', 'downloading'],
  ['媒体整理', '手动识别', 'unidentification'],
  ['媒体整理', '整理历史', 'history'],
  ['媒体整理', '文件管理', 'mediafile'],
  ['站点管理', '站点维护', 'site'],
  ['服务', '服务', 'service'],
  ['系统设置', '系统设置', 'basic'],
  ['系统设置', '用户管理', 'users'],
  ['系统设置', '媒体服务器', 'mediaserver'],
  ['系统设置', '下载盘设置', 'downloader'],
].filter(
  ([permission, , path]) =>
    allowed(permission) && (session.admin || !['users', 'basic', 'mediaserver'].includes(path)),
)
