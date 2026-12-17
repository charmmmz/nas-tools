<script setup lang="ts">
import ProviderMark from './ProviderMark.vue'
import { computed, ref, watch } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute } from 'vue-router'
import {
  ArrowUpRight,
  Check,
  ChevronRight,
  Plus,
  Trash2,
  LockKeyhole,
  ShieldCheck,
  Plug,
  RefreshCw,
  Folder,
} from '@lucide/vue'
import { request, session } from './api'
import { mediaTestBlocker, mediaWebUrl, sameServerAddress } from './mediaServer'
import ResourceModal from './ResourceModal.vue'
import Notice from './Notice.vue'

type Value = string | boolean | string[]
type Field = {
  key: string
  label: string
  kind: string
  options?: Record<string, string>
  configured?: boolean
  required?: boolean
}
type Card = {
  wishEnabled?: boolean
  id: string
  title: string
  fields: Field[]
  values: Record<string, Value>
  version: string
  remove?: boolean
  create?: boolean
}
type Result = {
  message?: string
  preview?: string
  hits?: string[]
  count?: number
  layout?: {
    source: string
    target: string
    category: string
    mode: string
    extra: string
    size: string
    warnings: string[]
    metadata: string[]
    scrape: boolean
  }
}
const props = defineProps<{ section: string }>()
const route = useRoute()
const cache = useQueryClient()
const endpoint = 'studio/' + props.section
const selected = ref('')
const draft = ref<Record<string, Value>>({})
const dirty = ref(false),
  pending = ref(false),
  testing = ref(false),
  error = ref(''),
  message = ref('')
const confirm = ref<'remove' | 'save'>()
const sample = ref<Result>()

const {
  data,
  isPending,
  error: loadError,
  refetch,
} = useQuery({
  queryKey: ['studio', session.scope, props.section],
  queryFn: ({ signal }) => request<{ cards: Card[] }>(endpoint, signal),
  refetchOnWindowFocus: false,
  refetchOnReconnect: false,
  gcTime: 0,
})
const cards = computed<Card[]>(() => {
  const list = data.value?.cards || []
  return props.section === 'basic' && session.admin && data.value
    ? [...list, { id: 'roles', title: '工具权限', fields: [], values: {}, version: '' }]
    : list
})
const item = computed(() => cards.value.find((c) => c.id === selected.value))
const media = computed(() => {
  const card = item.value
  if (props.section !== 'mediaserver' || !card) return
  const host = card.id + '.host'
  const web = card.id + '.web_host'
  const key = card.id + '.api_key'
  const saved = String(card.values[host] || '')
  const server = String(draft.value[host] || '').trim()
  const external = String(draft.value[web] || '').trim()
  const hasWeb = Object.hasOwn(card.values, web)
  const unchanged = sameServerAddress(server, saved)
  const moved = !!saved && !unchanged
  const link = hasWeb ? mediaWebUrl(external || server) : ''
  return {
    host, web, key, server, hasWeb, moved, unchanged, link,
    blocked: mediaTestBlocker(saved, server),
    invalidWeb: !!external && !link && external !== card.values[web],
    canMove: hasWeb && moved && !external && !card.values[web] && !!link,
    missingKey: moved && !draft.value[key] && card.fields.some((f) => f.key === key && f.configured),
  }
})
function useExternalAddress() {
  const m = media.value
  if (!m?.canMove || pending.value || !item.value) return
  // A key entered for another host must never be submitted to the saved host.
  draft.value[m.key] = ''
  draft.value[m.host] = item.value.values[m.host]
  draft.value[m.web] = m.server
}
const diff = computed(() =>
  Object.fromEntries(
    Object.entries(draft.value).filter(
      ([k, v]) =>
        JSON.stringify(v) !== JSON.stringify(item.value?.values[k]) &&
        !(k === media.value?.host && media.value.unchanged) &&
        !(v === '' && item.value?.fields.some((f) => f.key === k && ['secret', 'proxy'].includes(f.kind))),
    ),
  ),
)
const titleMap: Record<string, string> = {
  users: '用户与权限',
  directorysync: '监控目录',
  groups: '规则组',
  site: '站点',
  brushtask: '刷流任务',
  torrent_remove: '自动删种',
  notification: '通知渠道',
  downloaddir: '下载目录',
  disks: '下载盘',
  download_setting: '下载方案',
  customwords: '识别词',
  filterrule: '过滤规则',
  userdownloader: '自定义下载器',
}
const icon: Record<string, string> = {
  plex: 'P',
  jackett: 'Ja',
  prowlarr: 'Pr',
  qbittorrent: 'qb',
  transmission: 'Tr',
  assrt: '字',
}
const testable = ['downloader', 'indexer', 'mediaserver'].includes(props.section)
const services = testable || props.section === 'subtitle'
const network = computed(() => props.section === 'basic' && selected.value === 'network')
const testLabel = computed(() => {
  if (testing.value) return '测试中…'
  if (network.value) return '核对网络草稿'
  if (media.value) return '测试后台连接'
  return dirty.value ? '测试草稿连接' : '测试所选服务'
})
const layout = ['directorysync', 'library', 'tmdbcache'].includes(props.section)
const kind = ref('movie')
const title = ref('Interstellar.2014.2160p.UHD.REMUX')
const size = ref(67.8)
const episodes = ref(0)
const serviceOnly = ref(false)
const purposes = { wish: '想看', do: '在看', collect: '看过' }
const scope = computed({
  get: () =>
    String(draft.value['douban.types'] || '')
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
  set: (keys: string[]) => {
    draft.value['douban.types'] = keys.join(',')
  },
})
const selectedLists = computed(() =>
  Object.entries(purposes)
    .filter(([key]) => key !== 'collect' && (key !== 'wish' || item.value?.wishEnabled == null) && scope.value.includes(key))
    .map(([, v]) => v)
    .join('、'),
)
const auto = computed(() =>
  [
    draft.value['douban.auto_search'] ? '自动搜索并下载' : '',
    draft.value['douban.auto_rss'] ? '加入共享追更' : '',
  ]
    .filter(Boolean)
    .join('、'),
)
const target = computed(() => {
  const key = item.value?.fields.find((f) => f.kind === 'url' || f.kind === 'host')?.key
  const port = item.value?.fields.find((f) => f.kind === 'port')?.key
  return [
    item.value?.title,
    key && draft.value[key],
    port && draft.value[port] ? '端口 ' + draft.value[port] : '',
  ]
    .filter(Boolean)
    .join(' · ')
})
watch([kind, title, size, episodes], () => {
  sample.value = undefined
  error.value = message.value = ''
})
function reset(card: Card) {
  serviceOnly.value = false
  draft.value = JSON.parse(JSON.stringify(card.values))
  selected.value = card.id
  message.value = error.value = ''
  dirty.value = false
  sample.value = undefined
}
function leave() {
  return !pending.value && (!dirty.value || window.confirm('放弃尚未保存的修改？'))
}
onBeforeRouteLeave(leave)
onBeforeRouteUpdate(leave)
function pick(id: string) {
  const c = cards.value.find((v) => v.id === id)
  if (c && c.id !== selected.value && leave()) reset(c)
}
watch(
  data,
  () => {
    const list = cards.value
    const active = list.find((c) =>
      Object.entries(c.values).some(
        ([k, v]) =>
          ['media.media_server', 'pt.search_indexer', 'pt.pt_client', 'subtitle.server'].includes(k) &&
          v === c.id,
      ),
    )
    const card =
      list.find((c) => c.id === (selected.value || route.query.editor)) ||
      active ||
      list.find((c) => c.remove) ||
      list[0]
    if (card && !dirty.value) reset(card)
  },
  { immediate: true },
)
watch(
  draft,
  () => {
    dirty.value = !!Object.keys(diff.value).length
    sample.value = undefined
    message.value = error.value = ''
  },
  { deep: true, flush: 'sync' },
)
function secret(f: Field) {
  return f.kind === 'secret' || f.kind === 'proxy'
}
function type(f: Field) {
  return secret(f) ? 'password' : ['int', 'count', 'port', 'float'].includes(f.kind) ? 'number' : 'text'
}

const requiresPreview = computed(
  () =>
    (props.section === 'torrent_remove' && draft.value.ENABLED) ||
    (props.section === 'brushtask' && draft.value.STATE) ||
    props.section === 'directorysync',
)
const risky = computed(() => ['torrent_remove', 'brushtask'].includes(props.section))
const previewPath = computed(() => {
  const { SOURCE, DEST } = draft.value
  return props.section === 'directorysync' && SOURCE
    ? String(SOURCE) + '　→　' + String(DEST || '按片库配置')
    : ''
})
async function act(action: 'save' | 'remove' | 'test' | 'preview') {
  const card = item.value
  if (!card || pending.value) return
  pending.value = true
  testing.value = action === 'test' && (testable || network.value)
  message.value = error.value = ''
  try {
    const changes = { ...diff.value }
    if (action === 'test' && media.value) delete changes[media.value.web]
    const r = await request<Result>(endpoint, undefined, {
      action,
      confirm: true,
      version: card.version,
      id: card.id,
      changes,
      preview: sample.value?.preview,
      ...(action === 'test' && props.section === 'filterrule'
        ? { title: title.value, size: size.value, episodes: episodes.value }
        : {}),
      ...(layout ? { kind: kind.value } : {}),
    })
    if (action === 'test') {
      message.value = r.message || ''
      sample.value = r.layout ? r : undefined
      return
    }
    if (action === 'preview') {
      sample.value = r
      return
    }
    dirty.value = false
    if (action === 'remove') selected.value = ''
    await refetch()
    await cache.invalidateQueries({ queryKey: ['management'] })
    message.value = r.message || '已保存'
  } catch (e) {
    error.value = (e as Error).message
    sample.value = undefined
  } finally {
    pending.value = false
    testing.value = false
    confirm.value = undefined
  }
}
const importing = ref(false),
  raw = ref(''),
  parsed = ref<Result>()
async function importRules() {
  pending.value = true
  error.value = ''
  try {
    const r = await request<Result>(endpoint, undefined, {
      action: parsed.value ? 'import' : 'import-preview',
      raw: raw.value,
      confirm: true,
      preview: parsed.value?.preview,
    })
    if (!parsed.value) {
      parsed.value = r
      return
    }
    importing.value = false
    parsed.value = undefined
    raw.value = ''
    await refetch()
    message.value = r.message || '已导入'
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    pending.value = false
  }
}
const candidates = computed(() => cards.value.filter((c) => c.create))
const visible = computed(() => cards.value.filter((c) => !c.create))
const canSubmit = computed(() =>
  !pending.value && !media.value?.invalidWeb && !media.value?.missingKey && (item.value?.create || dirty.value),
)
function ask() {
  if (selected.value === 'roles' || !canSubmit.value) return
  if (requiresPreview.value && !sample.value) void act('preview')
  else confirm.value = 'save'
}
</script>
<template>
  <Notice loading-label="正在读取设置" v-if="loadError || isPending" :error="loadError" :busy="isPending" @retry="refetch()" />
  <section v-else-if="item" class="studio" :class="{ douban: section === 'douban', services }">
    <aside v-if="section !== 'douban'">
      <small>{{ titleMap[section] || '服务与选项' }}</small>
      <button
        v-for="c of visible"
        :key="c.id"
        class="opt"
        :aria-pressed="c.id === selected"
        @click="pick(c.id)"
      >
        <span v-if="services" class="service-mark" aria-hidden="true">
          <ProviderMark v-if="c.id === 'jellyfin' || c.id === 'emby'" :name="c.id" />
          <b v-else-if="icon[c.id]">{{ icon[c.id] }}</b>
        </span>
        <strong>{{ c.title }}</strong
        ><ChevronRight v-if="c.id === selected" />
      </button>
      <button v-if="candidates.length === 1" class="link" @click="pick(candidates[0].id)">
        <Plus />{{ candidates[0].title }}
      </button>
      <select
        v-else-if="candidates.length > 1"
        aria-label="新增通知渠道"
        :value="item.create ? selected : ''"
        @change="pick(($event.target as HTMLSelectElement).value)"
      >
        <option value="" disabled>新增通知渠道</option>
        <option v-for="c of candidates" :key="c.id" :value="c.id">{{ c.title }}</option>
      </select>
    </aside>
    <select
      v-if="section !== 'douban'"
      class="mobile-pick"
      aria-label="选择设置"
      :value="selected"
      @change="
        (e) => {
          pick((e.target as HTMLSelectElement).value)
          ;(e.target as HTMLSelectElement).value = selected
        }
      "
    >
      <option v-for="c of cards" :key="c.id" :value="c.id">{{ c.title }}</option>
    </select>
    <form :key="selected" @submit.prevent="ask" autocomplete="off">
      <header>
        <h2>{{ section === 'douban' ? '账号与同步' : item.title }}</h2>
        <button type="button" class="link" :disabled="pending" @click="leave() && reset(item)">
          <RefreshCw />还原
        </button>
      </header>
      <button type="button" v-if="section === 'groups'" class="link" @click="leave() && (importing = true)">
        导入规则组
      </button>
      <p v-if="section === 'downloaddir'">
        按列表顺序匹配。只影响后续任务，已有下载不会移动。更换路径前请确认原目录仍可访问。
      </p>
      <p v-else-if="section === 'users'">每个账号独立保存观看绑定和首页。管理员始终保留全部权限。</p>
      <section v-else-if="section === 'basic' && selected === 'roles'" class="preview-pane">
        <div class="tabs">
          <button type="button" :aria-pressed="!serviceOnly" @click="serviceOnly = false">管理员</button>
          <button type="button" :aria-pressed="serviceOnly" @click="serviceOnly = true">仅服务权限</button>
        </div>
        <p>只预览可用操作，不切换登录账号或更改权限。</p>
        <div
          class="review"
          v-for="(label, i) in [
            '检查已配置的服务连接',
            '测试草稿与修改网络',
            '运行调度',
            '备份与恢复',
            '查看全站日志和活动',
            '维护账号与凭据',
          ]"
          :key="label"
        >
          <span>{{ label }}</span>
          <small v-if="serviceOnly && i > 0"><LockKeyhole />不可用</small>
          <small v-else><Check />可用</small>
        </div>
      </section>
      <p v-else-if="section === 'brushtask'">
        预览最多检查最近 100 条 RSS，不发起下载。时段限制新增任务。刷流清理条件命中后会移除任务及文件。
      </p>
      <p v-else-if="risky">先核对匹配范围。启用后将自动执行，停用不会删除已有任务。</p>
      <p v-else-if="section === 'trakt'">更换 Client ID 后需重新授权。</p>
      <p v-else-if="section === 'library' && selected === 'paths'">
        每行一个容器内绝对路径。移除目录设置不会删除文件。
      </p>
      <fieldset v-if="selected !== 'roles'" :disabled="pending">
        <template v-for="f of item.fields" :key="f.key">
          <div v-if="section === 'douban' && f.key === 'douban.types'" class="multi">
            <strong>同步范围</strong>
            <label v-for="(label, id) in purposes" :key="id">
              <input type="checkbox" v-model="scope" :value="id" />{{ label }}
            </label>
          </div>
          <div
            v-else-if="
              ['media.media_server', 'pt.search_indexer', 'pt.pt_client', 'subtitle.server'].includes(f.key)
            "
            class="switch-line"
          >
            <span>当前服务 · {{ f.options?.[String(item.values[f.key])] || '未设置' }}</span>
            <span v-if="item.values[f.key] === selected" class="in-use"><Check />使用中</span>
            <button
              v-else
              class="link"
              type="button"
              @click="draft[f.key] = draft[f.key] === selected ? item.values[f.key] : selected"
            >
              {{ draft[f.key] === selected ? '取消切换' : '设为当前服务' }}
            </button>
          </div>
          <label v-else-if="f.kind === 'switch'" class="switch-line"
            ><span>{{ section === 'douban' && item.wishEnabled != null ? '在看 · ' : '' }}{{ f.label }}</span
            ><input type="checkbox" role="switch" v-model="draft[f.key]"
          /></label>
          <div v-else-if="f.kind === 'multi'" class="multi">
            <strong>{{ f.label }}</strong>
            <label v-for="(title, k) in f.options" :key="k"
              ><input type="checkbox" v-model="draft[f.key]" :value="k" />{{ title }}</label
            >
          </div>
          <label v-else :class="{ full: ['paths', 'area', 'path', 'list'].includes(f.kind) }">
            <span>{{ f.label }} <LockKeyhole v-if="secret(f)" /></span>
            <select v-if="f.kind === 'select'" v-model="draft[f.key]" :required="f.required">
              <option
                v-if="!Object.hasOwn(f.options || {}, String(draft[f.key]))"
                :value="draft[f.key]"
                disabled
              >
                {{ draft[f.key] || '请选择' }}
              </option>
              <option v-for="(title, k) in f.options" :key="k" :value="k">{{ title }}</option>
            </select>
            <textarea
              v-else-if="['area', 'paths'].includes(f.kind)"
              rows="3"
              :value="String(draft[f.key] || '')"
              @input="draft[f.key] = ($event.target as HTMLTextAreaElement).value"
            />
            <input
              v-else-if="f.kind !== 'proxy' || draft[f.key] !== false"
              :type="type(f)"
              :aria-label="media && f.kind === 'url' ? f.label : undefined"
              :aria-describedby="media && f.kind === 'url' ? f.key + '-help' : undefined"
              :aria-invalid="(f.key === media?.web && media.invalidWeb) || undefined"
              :spellcheck="f.kind === 'url' ? false : undefined"
              :autocapitalize="f.kind === 'url' ? 'none' : undefined"
              :inputmode="f.kind === 'url' ? 'url' : undefined"
              :value="draft[f.key]"
              @input="draft[f.key] = ($event.target as HTMLInputElement).value"
              :required="f.required && !f.configured"
              :step="f.kind === 'float' ? 'any' : undefined"
              :min="type(f) === 'number' ? 0 : undefined"
              :autocomplete="secret(f) ? 'new-password' : 'off'"
              :placeholder="
                f.key === media?.key && media.missingKey
                  ? '更换服务器需重新填写'
                  : f.configured
                    ? '已配置 · 留空保留'
                    : f.key === 'password'
                      ? '至少 8 位'
                      : f.kind === 'path'
                        ? '容器内绝对路径'
                        : ''
              "
            />
            <small v-if="f.key === media?.host" :id="f.key + '-help'">
              {{ media.hasWeb ? 'Row 9 读取片库，优先用内网地址。' : '测试直连需填写 Plex 服务器地址和 Token。' }}
            </small>
            <small v-if="f.key === media?.web" :id="f.key + '-help'" :class="{ danger: media.invalidWeb }">
              {{ media.invalidWeb ? '请填写 HTTP 或 HTTPS 根地址，去掉账号、参数和片段。' : '浏览器打开影片时使用，留空沿用服务器地址。' }}
            </small>
            <button
              type="button"
              v-if="f.kind === 'proxy' && f.configured"
              class="link"
              @click="draft[f.key] = draft[f.key] === false ? '' : false"
            >
              {{ draft[f.key] === false ? '已选停用 · 撤销' : '停用代理' }}
            </button>
          </label>
        </template>
      </fieldset>
      <section v-if="section === 'douban'" class="preview-pane" aria-live="polite">
        <strong>本次设置的用途</strong>
        <div v-if="scope.includes('wish') && item.wishEnabled != null" class="review">
          <span>想看</span><RouterLink class="link" to="/manage?item=douban&wish=1">
            {{ item.wishEnabled ? '按偏好自动追更' : '仅记录' }}<ChevronRight />
          </RouterLink>
        </div>
        <div v-if="selectedLists" class="review">
          <span>{{ selectedLists }}</span
          ><b>{{ auto || '不自动处理' }}</b>
        </div>
        <div v-if="scope.includes('collect')" class="review"><span>看过</span><b>仅记为已看</b></div>
        <p v-if="!scope.length">未选中任何列表，下次同步不会读取这三项。</p>
        <p
          v-else-if="
            !String(draft['douban.users'] || '').trim() ||
            !Number(draft['douban.days']) ||
            !Number(draft['douban.interval'])
          "
        >
          填好用户 ID、同步天数和间隔后，才会按以上设置同步。
        </p>
        <p v-if="scope.includes('collect') && selectedLists">
          同一账号的同一作品出现在多个列表时，已看优先，不触发下载或追更。
        </p>
        <p v-if="selectedLists && draft['douban.auto_rss']">共享追更对有订阅权限的成员可见。</p>
        <small>仅按选择预览用途，未读取豆瓣记录或执行同步。</small>
      </section>
      <section v-if="section === 'filterrule'" class="preview-pane">
        <strong>试匹配 · 当前草稿</strong>
        <label>种子发布名<input v-model.trim="title" :disabled="pending" maxlength="240" /></label>
        <label
          >大小 · GB<input
            type="number"
            min="0"
            max="100000"
            step="any"
            :disabled="pending"
            v-model.number="size"
        /></label>
        <label
          >集数 · 电影填 0<input
            type="number"
            min="0"
            max="9999"
            step="1"
            :disabled="pending"
            v-model.number="episodes"
        /></label>
        <small
          >按发布名与大小试算，剧集按单集平均大小计算。未提供促销信息，跳过相关条件。原规则继续生效。</small
        >
        <button class="alternate" type="button" :disabled="pending || !title" @click="act('test')">
          测试草稿规则
        </button>
      </section>
      <section v-if="layout" class="preview-pane">
        <strong>入库预览</strong>
        <div class="tabs">
          <button
            type="button"
            v-for="(label, k) in { movie: '电影', tv: '电视剧', anime: '动漫' }"
            :key="k"
            :disabled="pending"
            :aria-pressed="k === kind"
            @click="kind = k"
          >
            {{ label }}
          </button>
        </div>
        <small>使用固定样例与本页草稿，其他设置按已保存值计算。不移动文件或写入片库。</small>
        <button
          type="button"
          class="alternate"
          :disabled="pending"
          @click="act(section === 'directorysync' ? 'preview' : 'test')"
        >
          <Folder />{{ section === 'directorysync' ? '核对路径并预览' : '预览样例' }}
        </button>
        <template v-if="sample?.layout">
          <div class="review">
            <strong>{{ sample.layout.mode }} · {{ sample.layout.category }}</strong
            ><span>预计新增 {{ sample.layout.extra }}</span>
          </div>
          <div>
            <small>来源 · 样例 {{ sample.layout.size }}</small
            ><code>{{ sample.layout.source }}</code>
          </div>
          <div>
            <small>预计文件名与目录</small><code>{{ sample.layout.target }}</code>
          </div>
          <p>
            {{
              (sample.layout.scrape ? '刮削 · ' : '自动刮削已关闭 · 预设 ') +
              (sample.layout.metadata.join('、') || '未选项目')
            }}
          </p>
          <small>空间估算只含视频数据，目录和元数据另计。</small>
          <small v-for="warning in sample.layout.warnings" :key="warning" class="danger">{{ warning }}</small>
        </template>
      </section>
      <div v-if="media" class="studio-note server-note" id="media-check-note">
        <ShieldCheck />
        <div>
          <span v-if="media.blocked">{{ media.blocked }}</span>
          <template v-if="media.hasWeb && media.moved">
            <span>只改影片链接时，请保留原服务器地址。</span>
            <button v-if="media.canMove" type="button" class="link" :disabled="pending" @click="useExternalAddress">
              改填到 Web 外部地址
            </button>
            <small v-if="media.canMove && draft[media.key]">改填会恢复原服务器地址，并清除本次输入的 API Key。</small>
            <small v-if="media.missingKey">更换服务器需重新填写 API Key。</small>
          </template>
          <template v-else-if="!media.blocked">
            {{ media.hasWeb ? '后台测试只连接服务器地址。打开网页不会附带 API Key。' : '仅检查 Plex 直连，不登录云账号。更换地址时请重新填写凭据。' }}
          </template>
        </div>
      </div>
      <p class="studio-note" v-else-if="previewPath && !sample"><Folder />{{ previewPath }}</p>
      <p class="studio-note" v-else-if="item.fields.some(secret)">
        <ShieldCheck />已保存的凭据不会回传。更换服务地址时，请重新填写凭据。
      </p>
      <p v-if="sample && section === 'directorysync'" class="studio-note">{{ sample.message }}</p>
      <p v-else-if="sample && risky" class="studio-note">
        命中 {{ sample.count }} 个任务　{{ sample.hits?.join('、') }}
      </p>
      <p v-if="network" class="studio-note">仅核对本机端口、证书配对及已登记代理的端口。不会重启或改变当前连接。</p>
      <p v-if="testable && !media" class="studio-note">
        测试目标　{{ target }}。只连接本服务已登记的主机与路径，不切换正在使用的服务。
      </p>
      <p role="alert" v-if="error">
        {{ error }}
        <button
          type="button"
          class="link"
          @click="
            () => {
              if (leave()) {
                dirty = false
                refetch()
              }
            }
          "
        >
          刷新
        </button>
      </p>
      <p v-if="message" role="status">{{ message }}</p>
      <footer v-if="selected !== 'roles'">
        <a
          v-if="media?.link"
          class="link web-preview"
          :href="media.link"
          target="_blank"
          rel="noopener noreferrer"
          :title="media.link"
        >打开网页<ArrowUpRight /></a>
        <button
          v-if="item.remove"
          type="button"
          class="link danger"
          :disabled="pending"
          @click="confirm = 'remove'"
        >
          <Trash2 />移除
        </button>
        <button
          v-if="testable || network"
          class="alternate"
          type="button"
          :aria-describedby="media ? 'media-check-note' : undefined"
          :disabled="pending || !!media?.blocked || media?.missingKey"
          @click="act('test')"
        >
          <Plug />{{ testLabel }}
        </button>
        <button class="primary" :disabled="!canSubmit">
          <Check />{{
            pending && !testing
              ? '处理中…'
              : requiresPreview && !sample
                ? section === 'directorysync'
                  ? '核对路径'
                  : '预览命中'
                : '核对并保存'
          }}
        </button>
      </footer>
    </form>
    <ResourceModal v-if="importing" title="导入规则组" @close="!pending && (importing = false)">
      <div class="mg-dialog">
        <textarea
          v-model.trim="raw"
          style="width: 100%; min-height: 120px"
          maxlength="128000"
          placeholder="粘贴规则组导出码或 JSON"
          @input="parsed = undefined"
        />
        <p v-if="parsed">{{ parsed.message }} · {{ parsed.count }} 条 · {{ parsed.hits?.join('、') }}</p>
        <p v-if="error" role="alert">{{ error }}</p>
        <button class="primary" :disabled="!raw || pending" @click="importRules">
          {{ parsed ? '确认导入' : '预览' }}
        </button>
      </div>
    </ResourceModal>
    <ResourceModal
      v-if="confirm"
      :title="confirm === 'remove' ? '确认移除？' : '核对共享设置'"
      @close="!pending && (confirm = undefined)"
    >
      <div class="mg-dialog">
        <strong>{{ item.title }}</strong>
        <p v-if="confirm === 'remove'">
          {{
            section === 'users' ? '将撤销登录权限及观看绑定。' : '移除此项设置，其他用户也会受到影响。'
          }}媒体文件不会删除。
        </p>
        <template v-else>
          <p v-if="media && (diff['media.media_server'] || (media.hasWeb && (diff[media.host] || diff[media.key])))" class="danger">
            更换服务器或 API Key 可能需要重新绑定观看账号。使用跨端待播时，请先在原连接下解绑并确认撤销成功。
          </p>
          <p v-else-if="media?.hasWeb && Object.hasOwn(diff, media.web)">
            只更新所有账号打开影片的网页链接。后台连接、密钥和观看账号绑定保持不变。
          </p>
          <p v-else>修改仅涉及以下项目。共享设置会影响使用该服务的账号。</p>
          <div v-for="f in item.fields.filter((x) => Object.hasOwn(diff, x.key))" :key="f.key" class="review">
            <span>{{ f.label }}</span
            ><b>{{
              f.key === 'douban.types'
                ? Object.entries(purposes)
                    .filter(([id]) => scope.includes(id))
                    .map(([, name]) => name)
                    .join('、') || '不读取列表'
                : secret(f)
                  ? draft[f.key] === false
                    ? '停用代理'
                    : '替换凭据'
                  : f.kind === 'switch'
                    ? draft[f.key]
                      ? '开启'
                      : '关闭'
                    : f.options?.[String(draft[f.key])] || String(draft[f.key]) || '清空'
            }}</b>
          </div>
          <p v-if="risky" class="danger">
            {{
              sample ? '已核对 ' + sample.count + ' 个命中任务。' : '请核对任务启停状态、自动下载与移除规则。'
            }}
          </p>
        </template>
        <div class="mg-tools">
          <button class="alternate" :disabled="pending" @click="confirm = undefined">取消</button>
          <button class="primary" :disabled="pending" @click="act(confirm!)">
            {{ confirm === 'remove' ? '确认移除' : '保存修改' }}
          </button>
        </div>
      </div>
    </ResourceModal>
  </section>
</template>
<style scoped>
.studio {
  display: grid;
  grid-template-columns: minmax(180px, 27%) minmax(0, 1fr);
  gap: clamp(24px, 4vw, 54px);
  padding: 22px 0 50px;
  align-items: start;
}
.studio aside {
  display: grid;
  gap: 5px;
  border-right: 1px solid var(--line);
  padding-right: 18px;
}
.studio small,
.studio p {
  color: var(--quiet);
  font-size: 14px;
  line-height: 1.6;
}
.studio aside small {
  padding: 0 12px 8px;
}
.studio .opt {
  text-align: left;
  justify-content: flex-start;
  border-radius: 13px;
  gap: 10px;
  padding: 13px;
  min-height: 50px;
  overflow-wrap: anywhere;
}
.service-mark {
  --provider-size: 26px;
  width: var(--provider-size);
  height: var(--provider-size);
  color: var(--mark-ink);
  display: grid;
  place-items: center;
  flex: none;
}
@media (min-width: 761px) {
  .studio.services {
    grid-template-columns: minmax(232px, 27%) minmax(0, 1fr);
  }
}
.opt strong {
  flex: 1;
}
.opt:hover {
  background: var(--wash);
}
.opt[aria-pressed='true'] {
  background: var(--warm);
  color: var(--signal);
}
.studio header,
.studio footer,
.review {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.studio header h2 {
  font-size: 26px;
}
.studio form {
  display: grid;
  gap: 17px;
  max-width: 805px;
  min-width: 0;
}
.preview-pane {
  display: grid;
  gap: 11px;
  min-width: 0;
  padding: 18px;
  border-radius: 14px;
  border: 1px solid var(--line);
  overflow-wrap: anywhere;
}
.preview-pane .tabs,
.preview-pane .review {
  flex-wrap: wrap;
  gap: 6px;
}
.preview-pane .alternate {
  justify-self: start;
}
.preview-pane small {
  display: flex;
  gap: 6px;
  align-items: center;
  color: var(--quiet);
}
.preview-pane code {
  display: block;
  font: 13px/1.6 var(--mono);
  margin-top: 4px;
}
.preview-pane p {
  font-size: 14px;
  margin: 0;
}
.preview-pane .review {
  display: flex;
}
.studio fieldset {
  min-width: 0;
}
.studio fieldset {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  border: 0;
  padding: 0;
  margin: 0;
}
.studio .multi,
.studio .full,
.studio .switch-line {
  grid-column: 1/-1;
}
.studio label,
.studio .multi {
  display: grid;
  gap: 7px;
  font-size: 14px;
}
.studio .multi {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  padding: 12px 0;
}
.multi strong {
  grid-column: 1/-1;
}
.studio .multi label,
.studio .switch-line {
  display: flex;
  gap: 10px;
  align-items: center;
  min-height: 42px;
}
.studio .switch-line {
  justify-content: space-between;
  border-bottom: 1px solid var(--line);
}
.in-use {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex: none;
}
.studio label > span {
  color: var(--quiet);
}
.studio label svg {
  height: 14px;
  vertical-align: middle;
}
.studio :is(input:not([type='checkbox']), textarea, select) {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 11px;
  width: 100%;
  padding: 11px 12px;
  min-height: 44px;
  color: var(--ink);
  font: inherit;
}
.studio input[type='checkbox'] {
  accent-color: var(--signal);
  width: 17px;
  height: 17px;
}
.studio textarea {
  resize: vertical;
  line-height: 1.6;
}
.studio-note {
  display: flex;
  align-items: flex-start;
  min-width: 0;
  border-radius: 12px;
  background: var(--wash);
  padding: 14px;
  gap: 10px;
  overflow-wrap: anywhere;
}
.studio-note > svg {
  flex: none;
  margin-top: 2px;
}
.server-note {
  font-size: 14px;
  color: var(--quiet);
  line-height: 1.6;
}
.server-note .link {
  color: var(--signal);
  font-weight: 600;
}
.server-note small {
  margin-top: 4px;
}
.studio.services fieldset > label:not(.switch-line) {
  align-content: start;
  min-width: 0;
}
.web-preview {
  margin-right: auto;
  min-height: 40px;
  gap: 5px;
}
.studio .danger,
.studio [role='alert'] {
  color: light-dark(#9e3226, #ff998c);
}
.studio footer {
  justify-content: flex-end;
}
.studio footer .danger {
  margin-right: auto;
}
.review {
  border-bottom: 1px solid var(--line);
  padding: 10px 0;
  overflow-wrap: anywhere;
}
.studio .mobile-pick {
  display: none;
}
.studio.douban {
  grid-template-columns: minmax(0, 1fr);
}
.studio.douban .multi {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
@media (min-width: 850px) {
  .studio.douban form {
    grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr);
    max-width: none;
    column-gap: 40px;
    align-items: start;
  }
  .studio.douban form > * {
    grid-column: 1;
  }
  .studio.douban .preview-pane {
    grid-column: 2;
    grid-row: 2/4;
  }
}
@media (max-width: 760px) {
  .studio {
    grid-template-columns: 1fr;
    gap: 21px;
  }
  .studio aside {
    display: none;
  }
  .studio .mobile-pick {
    display: block;
  }
  .studio fieldset {
    grid-template-columns: 1fr;
  }
  .studio label {
    font-size: 16px;
  }
  .studio footer > * {
    min-height: 44px;
  }
  .studio.services footer {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  .studio.services footer .web-preview,
  .studio.services footer :only-child {
    grid-column: 1/-1;
    justify-self: end;
  }
  .server-note .link {
    display: flex;
    min-height: 40px;
  }
  .studio.services footer button {
    padding-inline: 8px;
    gap: 5px;
  }
}
</style>
