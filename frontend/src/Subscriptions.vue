<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { ChevronLeft, ChevronRight, Plus, Rss, Clock3, Pause, Play, Check } from '@lucide/vue'
import { request, allowed, session, classic } from './api'
import type { Work } from './following'
import Poster from './Poster.vue'
import ResourceModal from './ResourceModal.vue'
import FollowPicker from './FollowPicker.vue'
import Notice from './Notice.vue'
import './following.css'

type Rule = {
  title: string
  type?: string
  season?: number
  tmdbid?: string
  image?: string
  year?: string | number
  keyword?: string
  include?: string
  exclude?: string
  quality?: string
  upgrade?: boolean
  first?: number
  last?: number
  group?: number
  interval?: number
  url?: string
  parser?: string
  mode?: string
}
type Item = Rule & {
  id: number
  revision: string
  time?: string
  seasonLabel?: string
  enabled?: boolean
  editable?: boolean
  state?: string
  rules?: unknown
}
type Page = {
  items: Item[]
  more?: boolean
  qualities?: string[]
  groups?: Record<string, string>
  parsers?: Record<string, string>
}
const tabs = [['rules', '订阅'], ...(session.admin ? [['feeds', '自定义']] : []), ['history', '历史']]
const views = {
  edit: '订阅条件',
  add: '订阅条件',
  feed: '自定义订阅',
  parser: 'RSS 解析器',
  delete: '删除这条订阅记录？',
  toggle: '更改运行状态',
  pick: '新建订阅',
}
const cache = useQueryClient()
const tab = ref('rules'),
  page = ref(1),
  q = ref(''),
  keyword = ref(''),
  find = ref('')
const modal = ref<keyof typeof views>(),
  draft = ref<Rule & Partial<Item>>({ title: '' }),
  busy = ref(false)
const note = ref(''),
  errorText = ref(''),
  sample = ref(''),
  result = ref(''),
  xml = ref('')
const parsed = ref<{ title: string; linked: boolean }[]>([])
const { data, error, isFetching, refetch } = useQuery({
  queryKey: computed(() => ['subscriptions', tab.value, page.value, keyword.value] as const),
  queryFn: ({ signal, queryKey: [, type, n, name] }) =>
    request<Page>('subscriptions/' + type + '?page=' + n + '&q=' + encodeURIComponent(name), signal),
  staleTime: 10000,
})
const items = computed(
  () =>
    data.value?.items.filter(
      (i) => tab.value === 'history' || i.title?.toLowerCase().includes(q.value.trim().toLowerCase()),
    ) || [],
)
const custom = computed(() => modal.value === 'feed')
watch(q, (word, _, clean) => {
  if (tab.value !== 'history') return
  const timer = setTimeout(() => {
    page.value = 1
    keyword.value = word.trim()
  }, 250)
  clean(() => clearTimeout(timer))
})
watch(
  [draft, sample, xml],
  () => {
    result.value = ''
    parsed.value = []
    errorText.value = ''
  },
  { deep: true },
)
function change(key: string) {
  tab.value = key
  page.value = 1
  q.value = keyword.value = note.value = ''
}
function show(view: keyof typeof views, item?: Item | Work) {
  if (busy.value) return
  draft.value = {
    title: '',
    interval: 30,
    parser: Object.keys(data.value?.parsers || {})[0],
    mode: 'link',
    quality: '',
    group: 0,
    upgrade: false,
    ...item,
  }
  if (item && 'interval' in item) draft.value.interval = Number(item.interval)
  if (view === 'add') draft.value.tmdbid = String(item?.tmdbid || '')
  modal.value = view
  note.value = errorText.value = sample.value = result.value = xml.value = find.value = ''
  parsed.value = []
}
function open(r: Item) {
  show(tab.value === 'history' ? 'delete' : tab.value === 'rules' ? 'edit' : 'feed', r)
}
async function save(action = String(modal.value)) {
  if (busy.value) return
  busy.value = true
  errorText.value = ''
  try {
    const d = draft.value
    if (action === 'preview') {
      const res = await request<{ items: typeof parsed.value }>('subscriptions/preview', undefined, {
        mode: d.mode,
        sample: xml.value,
      })
      parsed.value = res.items
      result.value = res.items.length ? '仅展示前 20 项，链接已隐藏' : '没有找到 channel 下的 item'
      return
    }
    if (action === 'test') {
      const res = await request<{ result: string }>('subscriptions/test', undefined, {
        include: d.include,
        exclude: d.exclude,
        quality: d.quality,
        custom: custom.value,
        sample: sample.value,
      })
      result.value = res.result
      return
    }
    await request('subscriptions/' + action, undefined, { ...d })
    modal.value = undefined
    draft.value = { title: '' }
    note.value =
      action === 'delete'
        ? '记录已删除'
        : action === 'feed' && !d.id
          ? '已保存。新订阅默认暂停，请核对后启用。'
          : action === 'toggle'
            ? d.enabled
              ? '已暂停'
              : '已启用'
            : '已保存'
    if (action === 'delete' && items.value.length === 1 && page.value > 1) page.value--
    for (const key of ['following', 'subscriptions', 'films', 'film-subscriptions'])
      cache.invalidateQueries({ queryKey: [key] })
  } catch (e) {
    errorText.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
function close() {
  if (!busy.value) {
    modal.value = undefined
    draft.value = { title: '' }
  }
}
</script>

<template>
  <section class="r9-main sub-page">
    <RouterLink class="link" to="/following"><ChevronLeft />追更日程</RouterLink>
    <div class="r9-line">
      <h1>高级追更</h1>
      <div class="tabs">
        <button v-for="[k, t] of tabs" :key="k" :aria-pressed="tab === k" @click="change(k)">{{ t }}</button>
      </div>
      <button
        v-if="tab === 'feeds' || allowed('资源搜索')"
        class="primary"
        @click="tab === 'feeds' ? show('feed') : show('pick')"
      >
        <Plus />新建订阅
      </button>
    </div>
    <div class="r9-line">
      <input
        v-model="q"
        type="search"
        :placeholder="tab === 'feeds' ? '查找订阅源' : '按片名查找'"
        aria-label="查找订阅"
        maxlength="120"
      />
      <button v-if="tab === 'feeds'" class="link" @click="show('parser')">RSS 解析器<ChevronRight /></button>
      <small v-else>{{ tab === 'rules' ? '共享规则' : '共享记录' }}</small>
    </div>
    <p v-if="note" role="status"><Check /> {{ note }}</p>
    <Notice
      v-if="!items.length"
      :busy="isFetching"
      :error="error"
      :empty="q ? '没有匹配的订阅' : tab === 'history' ? '暂无完成的记录' : '暂无订阅'"
      @retry="refetch()"
    />
    <div v-for="r in items" :key="(r.type || tab) + r.id" class="r9-entry">
      <button class="summary" @click="open(r)">
        <Rss v-if="tab === 'feeds'" /><Clock3 v-else-if="tab === 'history'" /><Poster
          v-else
          class="thumb"
          :src="r.image"
        />
        <span
          ><strong>{{ r.title }}</strong>
          <small v-if="tab === 'feeds'"
            >{{ r.enabled ? '运行中' : '已暂停' }} · 每 {{ r.interval }} 分钟 ·
            {{ data?.parsers?.[r.parser || ''] || '原版解析器' }}</small
          >
          <small v-else-if="tab === 'history'">{{
            [r.year, r.seasonLabel, r.time].filter(Boolean).join(' · ')
          }}</small>
          <small v-else>{{
            [
              r.type === 'TV' ? '第 ' + r.season + ' 季' : '电影',
              r.last ? (r.first || 1) + '–' + r.last + ' 集' : '',
              r.quality,
              r.upgrade ? '允许升级' : '',
              r.state === 'P' ? '已暂停' : '',
            ]
              .filter(Boolean)
              .join(' · ')
          }}</small> </span
        ><ChevronRight />
      </button>
      <button
        v-if="tab === 'feeds'"
        class="small"
        :aria-label="r.enabled ? '暂停订阅' : '启用订阅'"
        @click="show('toggle', r)"
      >
        <Pause v-if="r.enabled" /><Play v-else />
      </button>
    </div>
    <div class="r9-line" v-if="tab === 'history' && (page > 1 || data?.more)">
      <button :disabled="page <= 1" @click="page--">上一页</button>第 {{ page }} 页<button
        :disabled="!data?.more"
        @click="page++"
      >
        下一页
      </button>
    </div>
    <ResourceModal
      v-if="modal"
      :title="modal === 'delete' && !session.admin ? '订阅记录' : views[modal]"
      @close="close"
    >
      <div class="sub-form">
        <div v-if="modal === 'pick'" class="follow-page">
          <div class="follow-body"><FollowPicker v-model="find" @pick="show('add', $event)" /></div>
        </div>
        <template v-else-if="modal === 'delete' || modal === 'toggle'">
          <strong>{{ draft.title }}</strong>
          <p v-if="modal === 'toggle'">
            {{ draft.enabled ? '暂停后将停止定时检查' : '启用后将按计划检查订阅源' }}，影响所有用户。
          </p>
          <p v-else>{{ draft.time }} · 删除记录会对所有人生效，媒体文件会保留。</p>
          <div class="r9-line">
            <RouterLink
              v-if="modal === 'delete' && allowed('资源搜索')"
              class="link"
              :to="{ path: '/search', query: { q: draft.title } }"
              >重新查找</RouterLink
            >
            <button v-if="session.admin" class="primary" :disabled="busy" @click="save()">
              {{ modal === 'delete' ? '删除记录' : draft.enabled ? '暂停订阅' : '启用订阅' }}
            </button>
          </div>
        </template>
        <template v-else-if="modal === 'parser'">
          <label>解析器名称<input maxlength="60" v-model="draft.title" /></label>
          <label
            >字段映射<select v-model="draft.mode">
              <option value="link">标题与链接</option>
              <option value="enclosure">标题与附件</option>
            </select></label
          >
          <label
            >RSS 样本<textarea
              rows="5"
              maxlength="64000"
              v-model="xml"
              placeholder="粘贴 XML 样本，测试时不会请求订阅源"
            ></textarea>
          </label>
          <button class="alternate" :disabled="busy || !xml.trim()" @click="save('preview')">测试解析</button>
          <div v-for="(r, i) in parsed" :key="i" class="r9-entry">
            {{ r.title || '缺少标题' }}<small>{{ r.linked ? '已找到链接' : '缺少链接' }}</small>
          </div>
          <div class="r9-line">
            <a :href="classic('rss_parser')" class="link">全部解析器</a
            ><button
              class="primary"
              :disabled="busy || !draft.title.trim() || !parsed.some((r) => r.linked && r.title)"
              @click="save()"
            >
              保存解析器
            </button>
          </div>
        </template>
        <template v-else-if="(modal === 'edit' && !draft.rules) || (custom && draft.id && !draft.editable)">
          <strong>{{ draft.title }}</strong>
          <p>该订阅使用了原版专有配置。</p>
          <a :href="classic(custom ? 'user_rss' : draft.type === 'TV' ? 'tv_rss' : 'movie_rss')" class="link"
            >在原版编辑<ChevronRight
          /></a>
        </template>
        <template v-else>
          <template v-if="custom">
            <label>订阅名称<input v-model="draft.title" maxlength="120" /></label>
            <label
              >RSS 地址<input
                type="url"
                v-model="draft.url"
                autocomplete="off"
                :placeholder="draft.id ? '留空保留原地址' : 'https://'"
                maxlength="4096"
            /></label>
            <div class="sub-pair">
              <label
                >解析器<select v-model="draft.parser">
                  <option v-for="(s, k) of data?.parsers" :key="k" :value="k">{{ s }}</option>
                </select></label
              >
              <label
                >间隔（分钟）<input v-model.number="draft.interval" type="number" min="5" max="10080"
              /></label>
            </div>
            <p>匹配后添加到共享订阅。新订阅初始为暂停状态。</p>
          </template>
          <template v-else>
            <strong>{{ draft.title }} {{ draft.year }}</strong>
            <label
              >自定义搜索词<input v-model="draft.keyword" maxlength="120" placeholder="默认使用片名"
            /></label>
            <div v-if="draft.type === 'TV'" class="sub-pair">
              <label
                >季<input
                  v-model.number="draft.season"
                  type="number"
                  :disabled="modal === 'edit'"
                  min="1"
                  max="999"
              /></label>
              <label
                >起始集<input v-model.number="draft.first" type="number" min="1" max="9999" placeholder="1"
              /></label>
              <label
                >截止集<input v-model.number="draft.last" type="number" min="1" max="9999" placeholder="自动"
              /></label>
            </div>
            <div class="sub-pair">
              <label
                >分辨率<select v-model="draft.quality">
                  <option value="">不限</option>
                  <option v-for="v of data?.qualities" :key="v">{{ v }}</option>
                </select></label
              >
              <label
                >规则组<select v-model.number="draft.group">
                  <option :value="0">默认</option>
                  <option :value="-1">不使用</option>
                  <option v-for="(s, k) of data?.groups" :key="k" :value="Number(k)">{{ s }}</option>
                </select></label
              >
            </div>
            <label class="sub-check"
              ><input type="checkbox" v-model="draft.upgrade" />允许版本升级（洗版）</label
            >
          </template>
          <label
            >包含关键词<input
              v-model="draft.include"
              :maxlength="custom ? 120 : 40"
              :placeholder="custom ? '多个关键词用 | 分隔' : '按原文匹配，例如 HEVC'"
          /></label>
          <label
            >排除关键词<input v-model="draft.exclude" maxlength="120" placeholder="多个关键词用 | 分隔"
          /></label>
          <div class="sub-pair">
            <input v-model="sample" aria-label="样本发布名" placeholder="粘贴发布名" maxlength="500" /><button
              class="alternate"
              :disabled="busy || !sample.trim()"
              @click="save('test')"
            >
              试匹配
            </button>
          </div>
          <small>试匹配仅检查关键词与分辨率。保存后影响所有用户。</small>
          <button
            class="primary"
            :disabled="
              busy || !draft.title.trim() || (custom && (!draft.parser || (!draft.id && !draft.url)))
            "
            @click="save()"
          >
            保存订阅
          </button>
        </template>
        <p v-if="result" role="status">{{ result }}</p>
        <p role="alert" v-if="errorText">{{ errorText }}</p>
      </div>
    </ResourceModal>
  </section>
</template>
<style scoped>
.sub-page {
  max-width: 940px;
}
@media (max-width: 620px) {
  .sub-page > .r9-line .tabs {
    order: 1;
    flex-basis: 100%;
    margin-top: 10px;
  }
  .sub-page > .r9-line input {
    flex: 1;
    width: 0;
  }
}
.summary {
  display: flex;
  gap: 18px;
  align-items: center;
  flex: 1;
  text-align: left;
  min-width: 0;
  min-height: 48px;
  justify-content: flex-start;
}
.summary span:not(.thumb) {
  flex: 1;
  min-width: 0;
}
.summary strong {
  font-size: 16px;
}
.summary small {
  margin-top: 6px;
  display: block;
}
.summary .thumb {
  width: 44px;
  height: 62px;
  object-fit: cover;
  border-radius: 5px;
  flex: none;
}
.sub-form {
  width: min(460px, 100%);
  display: grid;
  gap: 14px;
  min-width: 0;
}
.sub-form > strong {
  font-size: 19px;
}
.sub-form label {
  display: grid;
  gap: 7px;
  color: var(--quiet);
  min-width: 0;
}
.sub-pair,
.sub-form label.sub-check {
  display: flex;
  gap: 10px;
  align-items: center;
}
.sub-pair label,
.sub-pair input {
  flex: 1;
  min-width: 0;
}
.sub-form p {
  margin: 0;
}
.sub-page :deep(dialog) {
  width: min(510px, calc(100vw - 18px));
}
.sub-page :deep(.follow-body) {
  display: block;
  min-height: 0;
}
</style>
