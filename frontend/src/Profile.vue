<script setup lang="ts">
import { computed, ref, defineAsyncComponent } from 'vue'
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
  RotateCcw,
  Compass,
} from '@lucide/vue'
import { session, allowed, request } from './api'
import { canManage, destinations, pages } from './pages'
import { appearance, motion, setTheme, preset, density, families, resetAppearance } from './appearance'
import { usePreferences } from './resourceData'
import { weights, type Profile } from './resourceScore'
import Viewing from './Viewing.vue'
import ResourceProfile from './ResourceProfile.vue'
import ResourceModal from './ResourceModal.vue'
import SubtitlePreferences from './SubtitlePreferences.vue'
const AppearancePreview = defineAsyncComponent(() => import('./AppearancePreview.vue'))
const preview = ref(false)
const undoAppearance = ref<() => void>()
function restoreDefaults() {
  undoAppearance.value = resetAppearance()
}
function undoReset() {
  undoAppearance.value?.()
  undoAppearance.value = undefined
}
function previewDone(keep: boolean) {
  preview.value = false
  if (keep) undoAppearance.value = undefined
}
const homePages = destinations.filter((page) =>
  ['/discover', '/following', '/library', '/activity', '/resources', '/manage', '/profile'].includes(
    page.path,
  ),
)
const savedHome = ref(homePages.find((page) => page.path === '/' + session.home)?.path.slice(1) || 'default')
const home = ref(savedHome.value)
const homePreview = computed(() => homePages.find((page) => page.path === '/' + home.value) || pages[0])
const homeStatus = ref('')
async function saveHome() {
  pending.value = true
  homeStatus.value = ''
  try {
    const data = await request<{ home: string }>('home', undefined, { home: home.value })
    session.home = savedHome.value = home.value = data.home
    homeStatus.value = '个人首页已保存。已有书签仍会直达原页面。'
  } catch (e) {
    homeStatus.value = (e as Error).message
  } finally {
    pending.value = false
  }
}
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
    window.location.replace('/')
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
        <h2>我的首页</h2>
        <label class="r9-entry"
          >登录后打开
          <select v-model="home" :disabled="pending" @change="homeStatus = ''">
            <option value="default">默认 · {{ pages[0].name }}</option>
            <option v-for="page in homePages" :key="page.path" :value="page.path.slice(1)">
              {{ page.name }}
            </option>
          </select>
        </label>
        <div class="r9-entry">
          <RouterLink :to="homePreview.path" target="_blank" rel="noopener" class="link"
            >预览首页 <ArrowUpRight
          /></RouterLink>
          <button class="primary" :disabled="pending || home === savedHome" @click="saveHome">
            保存个人首页
          </button>
        </div>
        <p v-if="homeStatus" role="status">{{ homeStatus }}</p>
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
        <RouterLink class="r9-entry" v-if="session.admin || allowed('服务')" to="/operations"
          ><Activity />{{ session.admin ? '运行与维护' : '服务检查' }}<ChevronRight
        /></RouterLink>
      </section>
      <section>
        <Viewing />
        <SubtitlePreferences v-if="allowed('我的媒体库')" profile />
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
        <div class="skin-list" aria-label="主题配色">
          <button
            v-for="(label, i) in families[Number(appearance.dark)]"
            :key="label"
            :aria-pressed="(appearance.dark ? appearance.darkPreset : appearance.lightPreset) === i"
            @click="preset(i)"
          >
            <span :data-swatch="i" aria-hidden="true"><b>Row 9</b><i></i><i></i><i></i></span>{{ label }}
          </button>
        </div>
        <label class="r9-entry"
          >紧凑列表<input type="checkbox" :checked="appearance.compact" @change="density"
        /></label>
        <label class="r9-entry"
          >减少动态效果<input type="checkbox" :checked="appearance.reduce" @change="motion"
        /></label>
        <small>外观在此设备按账号保存。</small>
        <div class="r9-line">
          <button class="link" @click="restoreDefaults"><RotateCcw />恢复默认</button>
          <button v-if="allowed('探索')" class="alternate" @click="preview = true">
            <Compass />在发现页预览
          </button>
        </div>
        <p role="status" v-if="undoAppearance">
          已恢复默认外观。
          <button class="accent" @click="undoReset">撤销恢复</button>
        </p>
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
    <AppearancePreview v-if="preview && allowed('探索')" @done="previewDone" />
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
.skin-list {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin: 18px 0 8px;
}
.skin-list button {
  display: grid;
  gap: 6px;
  justify-content: stretch;
  font-size: 13px;
}
.skin-list span {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 5px;
  padding: 12px;
  text-align: left;
  border-radius: 12px;
  border: 1px solid var(--line);
  background: light-dark(#f7f6f1, #181917);
  color: light-dark(#22221f, #eeeae2);
}
.skin-list [data-swatch='1'] {
  background: light-dark(#eaeff1, #162029);
  color: light-dark(#223e4b, #daeaf9);
}
.skin-list [data-swatch='2'] {
  background: light-dark(#eee9e0, #232320);
  color: light-dark(#563d2b, #e6c893);
}
.skin-list b {
  grid-column: 1/-1;
  font: 600 17px Georgia;
}
.skin-list i {
  height: 26px;
  background: currentColor;
  opacity: 0.25;
  border-radius: 3px;
}
.skin-list i:nth-child(3) {
  opacity: 0.42;
}
.skin-list button[aria-pressed='true'] span {
  outline: 2px solid var(--signal);
}
.skin-list button[aria-pressed='true'] {
  color: var(--signal);
}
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
