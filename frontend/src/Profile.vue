<script setup lang="ts">
import { ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import {
  ChevronRight,
  ArrowUpRight,
  LogOut,
  Settings,
  SlidersHorizontal,
  Activity,
  History,
  Folder,
  Download,
} from '@lucide/vue'
import { session, allowed, request } from './api'
import { canManage } from './pages'
import { appearance, motion, setTheme } from './appearance'
import { usePreferences } from './resourceData'
import { weights, type Profile } from './resourceScore'
import Viewing from './Viewing.vue'
import ResourceProfile from './ResourceProfile.vue'
import ResourceModal from './ResourceModal.vue'
const themes = { auto: '自动', light: '浅色', dark: '深色' } as const
const { preferences, save, saving, message, ready, failed, retry } = usePreferences(allowed('资源搜索'))
const layouts = { desktop: '桌面端', mobile: '手机端' } as const
const {
  data: titles,
  refetch: loadTitles,
  error: titleError,
} = useQuery({
  queryKey: ['title-modes'],
  enabled: allowed('资源搜索'),
  staleTime: 0,
  queryFn: ({ signal }) => request<Record<keyof typeof layouts, string>>('resource-titles', signal),
})
const edit = ref(false),
  logout = ref(false),
  pending = ref(false),
  failure = ref('')
async function profile(value: Profile) {
  if (await save({ profile: value })) edit.value = false
}
async function selectMode(layout: keyof typeof layouts, event: Event) {
  const el = event.target as HTMLSelectElement
  pending.value = true
  failure.value = ''
  try {
    await request('resource-titles', undefined, { layout, mode: el.value })
    await loadTitles()
  } catch (e) {
    failure.value = (e as Error).message
    el.value = titles.value?.[layout] || ''
  } finally {
    pending.value = false
  }
}
async function signOut() {
  if (pending.value) return
  pending.value = true
  failure.value = ''
  try {
    await request('logout', undefined, {})
    document.documentElement.style.visibility = 'hidden'
    window.location.replace('/?next=ui/')
  } catch (e) {
    failure.value = (e as Error).message
    pending.value = false
  }
}
</script>
<template>
  <section class="r9-main">
    <div class="r9-line">
      <h1>个人中心</h1>
      <button class="alternate" @click="logout = true"><LogOut />退出登录</button>
    </div>
    <div class="r9-pair">
      <section>
        <div class="id-block">
          <span>{{ session.username?.slice(0, 1).toUpperCase() }}</span>
          <div>
            <h2>{{ session.username }}</h2>
            <small>{{ session.admin ? '管理员' : '个人账号' }}</small>
          </div>
        </div>
        <h2>常用入口</h2>
        <RouterLink class="r9-entry" to="/discover?customize=1" v-if="allowed('探索')"
          ><SlidersHorizontal />定制首页<ChevronRight
        /></RouterLink>
        <RouterLink class="r9-entry" to="/resources" v-if="allowed('资源搜索')"
          ><History />资源搜索与历史<ChevronRight
        /></RouterLink>
        <RouterLink class="r9-entry" to="/activity?tools=1" v-if="allowed('下载管理')"
          ><Download />下载管理<ChevronRight
        /></RouterLink>
        <RouterLink class="r9-entry" to="/files" v-if="allowed('媒体整理')"
          ><Folder />文件与整理<ChevronRight
        /></RouterLink>
        <RouterLink class="r9-entry" v-if="canManage" to="/manage"
          ><Settings />管理与设置<ChevronRight
        /></RouterLink>
        <RouterLink class="r9-entry" v-if="session.admin" to="/operations"
          ><Activity />运行与维护<ChevronRight
        /></RouterLink>
        <a class="r9-entry" href="/"><ArrowUpRight />返回原版<ChevronRight /></a>
      </section>
      <section>
        <Viewing />
        <template v-if="ready">
          <button class="r9-entry" @click="edit = true">
            播放设备<small>{{
              preferences.profile
                ? [preferences.profile.device, preferences.profile.player].join(' · ')
                : '尚未设置'
            }}</small
            ><ChevronRight />
          </button>
          <label class="r9-entry"
            >做种权重<select
              :value="preferences.weight"
              :disabled="saving"
              @change="
                save({
                  weight: Number(($event.target as HTMLSelectElement).value) as (typeof weights)[number],
                })
              "
            >
              <option v-for="v in weights" :value="v" :key="v">{{ v }} 分</option>
            </select></label
          >
          <p role="alert" v-if="message && !edit">{{ message }}</p>
        </template>
        <button class="link" v-if="failed" @click="retry()">重新读取设备设置</button>
        <h2>外观与交互</h2>
        <div class="r9-entry">
          主题
          <div class="tabs">
            <button
              v-for="(t, k) of themes"
              :key="k"
              :aria-pressed="appearance.theme === k"
              @click="setTheme(k)"
            >
              {{ t }}
            </button>
          </div>
        </div>
        <label class="r9-entry"
          >减少动态效果<input type="checkbox" :checked="appearance.reduce" @change="motion"
        /></label>
        <template v-if="titles"
          ><h2>资源标题</h2>
          <label v-for="(label, key) of layouts" :key="key" class="r9-entry"
            >{{ label }}
            <select :value="titles[key]" :disabled="pending" @change="selectMode(key, $event)">
              <option value="release">完整发布名</option>
              <option value="specs">解析规格</option>
            </select>
          </label>
        </template>
        <button v-if="titleError" @click="loadTitles()">重试读取标题偏好</button>
        <p v-if="failure && !logout" role="alert">{{ failure }}</p>
      </section>
    </div>
    <ResourceProfile
      v-if="edit"
      :profile="preferences.profile"
      :busy="saving"
      :error="message"
      @close="edit = false"
      @save="profile"
    />
    <ResourceModal v-if="logout" title="退出登录？" @close="logout = false">
      <p>结束当前账号的浏览器会话，保留个人设置和下载任务。</p>
      <p v-if="failure" role="alert">{{ failure }}</p>
      <div class="r9-line">
        <button class="link" @click="logout = false">取消</button
        ><button class="primary" :disabled="pending" @click="signOut">退出登录</button>
      </div>
    </ResourceModal>
  </section>
</template>
<style scoped>
.id-block {
  display: flex;
  gap: 18px;
  align-items: center;
  margin: 8px 0 36px;
  overflow-wrap: anywhere;
}
.id-block > span {
  background: var(--warm);
  color: var(--signal);
  font: italic 32px var(--latin);
  display: grid;
  place-items: center;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  flex: none;
}
.id-block h2 {
  margin: 0 0 4px;
}
.r9-entry small {
  margin-left: auto;
}
.r9-entry small + svg {
  margin-left: 0;
}
</style>
