<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Activity, ChevronLeft, ChevronRight, Search, Shield } from '@lucide/vue'
import { allowed, session, request } from './api'
import { groups, tabs, type Tab } from './management'
import ManagementSettings from './ManagementSettings.vue'
import SettingsStudio from './SettingsStudio.vue'
import DoubanWish from './DoubanWish.vue'
import Operations from './Operations.vue'
import SearchSettings from './SearchSettings.vue'
import ServerAccess from './ServerAccess.vue'
import './management.css'

const route = useRoute(),
  router = useRouter()
const operations = computed(() => route.path === '/operations')
const tab = computed<Tab>(() =>
  typeof route.query.tab === 'string' && Object.hasOwn(tabs, route.query.tab)
    ? (route.query.tab as Tab)
    : 'overview',
)
const query = ref('')
const groupIndex = computed({
  get() {
    const index = Number(route.query.group)
    return Number.isInteger(index) && groups[index] ? index : 0
  },
  set(group: number) {
    query.value = ''
    router.replace({ path: '/manage', query: { group } })
  },
})
const item = computed(() => groups.flatMap((g) => g.items).find((i) => !i.tab && i.id === route.query.item))
const direct = computed(() =>
  ['downloaddir', 'disks', 'groups', 'douban', 'mdblist', 'userdownloader'].includes(item.value?.id || ''),
)
const editable = computed(
  () => session.admin && !!item.value && !['sitelist', 'statistics'].includes(item.value.id),
)
const editing = computed(() => editable.value && (direct.value || route.query.edit === '1'))
const toolStatus = ref(''),
  checking = ref(false)
async function check(section: string) {
  checking.value = true
  toolStatus.value = ''
  try {
    toolStatus.value = (await request<{ message: string }>('service-tools', undefined, { section })).message
  } catch (e) {
    toolStatus.value = (e as Error).message
  } finally {
    checking.value = false
  }
}
const matching = computed(() =>
  groups
    .flatMap((g, index) => g.items.map((i) => ({ ...i, index, category: g.title })))
    .filter((i) => {
      const term = query.value.trim().toLowerCase()
      return term
        ? [i.category, i.title, i.id, i.description].join(' ').toLowerCase().includes(term)
        : i.index === groupIndex.value
    }),
)
</script>
<template>
  <section class="inner mg" :class="{ 'ops-page': operations && session.admin }">
    <template v-if="operations && session.admin">
      <RouterLink class="link" to="/manage?group=4"><ChevronLeft />管理与设置</RouterLink>
      <Operations :key="tab" :tab="tab" />
    </template>
    <section v-else-if="operations && allowed('服务')" class="mg-body">
      <RouterLink class="link" to="/manage"><ChevronLeft />管理与设置</RouterLink>
      <h1>服务检查</h1>
      <p class="mg-note">可检查当前连接。调度和手动运行由管理员维护。</p>
      <button
        v-for="(name, k) in { mediaserver: '媒体服务器', downloader: '下载器', indexer: '索引器' }"
        class="mg-line"
        :key="k"
        :disabled="checking"
        @click="check(k)"
      >
        <strong class="mg-grow">{{ name }}</strong> 测试连接 <ChevronRight />
      </button>
      <p v-if="checking"><LoadingStatus label="正在连接服务" /></p>
      <p v-else role="status">{{ toolStatus }}</p>
    </section>
    <DoubanWish v-else-if="session.admin && item?.id === 'douban' && route.query.wish === '1'" />
    <template v-else-if="item">
      <RouterLink
        class="link"
        :to="{ path: '/manage', query: { group: groups.findIndex((g) => g.items.includes(item!)) } }"
        ><ChevronLeft />管理与设置</RouterLink
      >
      <div class="mg-top">
        <h1>{{ item.title }}</h1>
        <RouterLink v-if="session.admin && item.id === 'douban'" class="alternate" to="/manage?item=douban&wish=1">
          想看自动追更<ChevronRight />
        </RouterLink>
        <div v-if="editable && !direct" class="mg-tools">
          <RouterLink
            class="alternate"
            :to="{
              path: '/manage',
              query: { ...route.query, edit: editing ? undefined : '1', editor: undefined },
            }"
            >{{ editing ? '返回概览' : item.id === 'users' ? '编辑用户与权限' : '编辑配置' }}</RouterLink
          >
        </div>
        <small v-else-if="!session.admin && item.id !== 'sitelist'" class="mg-note">只读</small>
      </div>
      <SettingsStudio v-if="editing" :key="item.id" :section="item.id" />
      <div v-else-if="item.id === 'basic' && session.admin" class="mg-body">
        <ServerAccess /><SearchSettings />
        <RouterLink class="mg-line" to="/manage?item=basic&edit=1&editor=roles">
          <span class="mg-grow"><strong>工具权限</strong><small>预览管理员与仅服务权限的区别</small></span
          ><ChevronRight />
        </RouterLink>
        <RouterLink class="mg-line" to="/profile"
          ><span class="mg-grow"><strong>个人首页</strong><small>选择当前账号登录后打开的页面</small></span
          ><ChevronRight
        /></RouterLink>
      </div>
      <ManagementSettings v-else :key="item.id" :setting="item" />
    </template>
    <template v-else>
      <span class="mg-meta"><Shield />{{ session.admin ? '管理员 · 共享配置' : '按账号权限显示' }}</span>
      <div class="mg-top">
        <h1>管理与设置</h1>
        <RouterLink v-if="session.admin" class="alternate" to="/operations"
          ><Activity />运行与维护</RouterLink
        >
      </div>
      <label class="r9-search"
        ><Search /><input
          v-model="query"
          type="search"
          aria-label="搜索设置、规则或服务"
          placeholder="搜索设置、规则或服务"
      /></label>
      <div class="mg-split">
        <aside aria-label="设置分组">
          <button
            v-for="(g, i) in groups"
            :key="g.title"
            :aria-pressed="!query.trim() && groupIndex === i"
            @click="groupIndex = i"
          >
            <component :is="g.icon" /><strong class="mg-grow">{{ g.title }}</strong
            ><small>{{ g.items.length }}</small>
          </button>
        </aside>
        <select v-if="!query.trim()" v-model="groupIndex" class="mg-groups" aria-label="设置分组">
          <option v-for="(g, i) in groups" :key="g.title" :value="i">
            {{ g.title }} · {{ g.items.length }}
          </option>
        </select>
        <div>
          <h2>{{ query.trim() ? '搜索结果' : groups[groupIndex]?.title }}</h2>
          <RouterLink
            v-for="choice in matching"
            :key="choice.id"
            class="mg-line"
            :to="
              choice.tab
                ? { path: '/operations', query: session.admin ? { tab: choice.tab } : {} }
                : { path: '/manage', query: { item: choice.id, group: choice.index } }
            "
          >
            <span class="mg-grow"
              ><strong>{{ choice.title }}</strong
              ><small>{{ choice.description }}</small></span
            ><ChevronRight />
          </RouterLink>
          <p v-if="!matching.length" class="mg-note">没有匹配的设置。</p>
        </div>
      </div>
    </template>
  </section>
</template>
