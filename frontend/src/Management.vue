<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Activity, ArrowUpRight, ChevronLeft, ChevronRight, Search, Shield } from '@lucide/vue'
import { classic, session } from './api'
import { groups, tabs, type Tab } from './management'
import ManagementSettings from './ManagementSettings.vue'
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
  <section class="inner mg">
    <template v-if="operations && session.admin">
      <RouterLink class="link" to="/manage?group=4"><ChevronLeft />管理与设置</RouterLink>
      <Operations :key="tab" :tab="tab" />
    </template>
    <template v-else-if="item">
      <RouterLink
        class="link"
        :to="{ path: '/manage', query: { group: groups.findIndex((g) => g.items.includes(item!)) } }"
        ><ChevronLeft />管理与设置</RouterLink
      >
      <div class="mg-top">
        <h1>{{ item.title }}</h1>
        <a class="alternate" :href="classic(item.id)">原版设置<ArrowUpRight /></a>
      </div>
      <div v-if="item.id === 'basic' && session.admin" class="mg-body">
        <ServerAccess /><SearchSettings />
        <RouterLink class="mg-line" to="/release"
          ><span class="mg-grow"><strong>默认入口</strong><small>查看新版切换条件</small></span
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
      <label class="mg-search"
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
          <template v-for="choice in matching" :key="choice.id">
            <a
              v-if="choice.original || (choice.tab && !session.admin)"
              class="mg-line"
              :href="classic(choice.tab ? 'service' : choice.id)"
            >
              <span class="mg-grow"
                ><strong>{{ choice.title }}</strong
                ><small>{{ choice.description }}</small></span
              ><ArrowUpRight aria-label="在原版打开" />
            </a>
            <RouterLink
              v-else
              class="mg-line"
              :to="
                choice.tab
                  ? { path: '/operations', query: { tab: choice.tab } }
                  : { path: '/manage', query: { item: choice.id, group: choice.index } }
              "
            >
              <span class="mg-grow"
                ><strong>{{ choice.title }}</strong
                ><small>{{ choice.description }}</small></span
              ><ChevronRight />
            </RouterLink>
          </template>
          <p v-if="!matching.length" class="mg-note">没有匹配的设置。</p>
          <p v-else-if="matching.some((c) => c.original || (c.tab && !session.admin))" class="mg-note">
            标有 ↗ 的功能在原版打开。
          </p>
        </div>
      </div>
    </template>
  </section>
</template>
