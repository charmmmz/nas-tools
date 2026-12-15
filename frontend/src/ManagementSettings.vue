<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight, Search, RefreshCw } from '@lucide/vue'
import { allowed, session } from './api'
import { bytes } from './queue'
import { type Entry, type Setting, useManagement } from './management'
import ManagementConfirm from './ManagementConfirm.vue'
import Notice from './Notice.vue'
import ResourceModal from './ResourceModal.vue'

const props = defineProps<{ setting: Setting }>()
const key = props.setting.id
const catalog = ['filterrule', 'site', 'customwords'].includes(key)
const searchable = catalog || key === 'statistics'
const browse = key === 'sitelist'
const remote = browse || key === 'tmdbcache'
const term = ref(''),
  submitted = ref(''),
  site = ref(''),
  page = ref(0),
  order = ref(0)
const query = computed(() =>
  remote ? '?' + new URLSearchParams({ q: submitted.value, site: site.value, page: String(page.value) }) : '',
)
const { data, isPending, error, refetch, isFetching, rows, pending, result, failure, confirm, run } =
  useManagement(key, query)
const choices = computed(() => data.value?.choices || {})
const visible = computed(() => {
  if (!searchable) return rows.value
  const matches = rows.value.filter((r) =>
    [r.name, r.detail, r.include, r.exclude]
      .join(' ')
      .toLowerCase()
      .includes(term.value.trim().toLowerCase()),
  )
  if (order.value === 1) matches.reverse()
  if (order.value === 2)
    matches.sort((a, b) =>
      key === 'filterrule' ? Number(a.priority) - Number(b.priority) : Number(b.enabled) - Number(a.enabled),
    )
  return matches
})
const checked = ref<Entry[]>([]),
  edit = ref<Entry[]>([]),
  priority = ref(0),
  include = ref(''),
  exclude = ref('')
const selected = computed(() => visible.value.filter((item) => checked.value.includes(item)))
const assign = ref<Entry>(),
  media = ref(''),
  sample = ref(''),
  group = ref(''),
  size = ref(0),
  activation = ref('')
watch(rows, () => {
  checked.value = []
})
watch(
  () => data.value?.groups,
  (groups) => {
    if (groups && !groups.some((g) => g.id === group.value))
      group.value = (groups.find((g) => g.default) || groups[0])?.id || ''
  },
)
function search() {
  const oldQuery = query.value
  page.value = 0
  submitted.value = term.value.trim()
  if (remote && query.value === oldQuery) refetch()
}
function editSelection(items: Entry[]) {
  edit.value = items
  priority.value = Number(items[0].priority)
  include.value = items[0].include || ''
  exclude.value = items[0].exclude || ''
}
function change(items: Entry[], enabled?: boolean) {
  const terms =
    key === 'filterrule' && items.length === 1 ? { include: include.value, exclude: exclude.value } : {}
  const body = {
    rows: items.map(({ id, version }) => ({ id, version })),
    ...(enabled === undefined ? { priority: priority.value, ...terms } : { enabled }),
  }
  const title =
    enabled === undefined
      ? '保存修改'
      : (enabled ? '启用' : '停用') +
        ({ site: '订阅', customwords: '识别词', directorysync: '目录监控' }[key] || '')
  const detail =
    enabled === undefined
      ? '优先级设为 ' +
        priority.value +
        (key === 'filterrule' && items.length === 1 ? '，同时保存包含和排除规则。' : '。')
      : key === 'site'
        ? '只更改 RSS 订阅状态，签到和刷流设置不变。'
        : key === 'directorysync'
          ? '修改后将重载目录监控，可能触发自动整理。'
          : '修改后将重新加载识别词。'
  confirm.value = {
    title,
    description:
      '共 ' +
      items.length +
      ' 项，影响所有账号。' +
      detail +
      ' ' +
      items
        .slice(0, 3)
        .map((r) => r.name)
        .join('、') +
      (items.length > 3 ? '…' : ''),
    action: 'edit',
    body,
  }
}
function bind() {
  if (!assign.value) return
  const user = assign.value
  confirm.value = {
    title: media.value ? '分配观看账号' : '解除绑定',
    description: media.value
      ? user.name + ' 将能看到 ' + choices.value[media.value] + ' 的续播进度、观看记录与推荐。'
      : user.name + ' 将恢复片库精选，媒体服务器上的观看记录不受影响。',
    action: 'assign',
    body: { account: user.id, server: data.value?.server, media_user: media.value },
  }
}
async function apply() {
  const action = confirm.value?.action
  const reply = await run()
  if (!reply) return
  edit.value = []
  assign.value = undefined
  if (key === 'trakt') activation.value = action === 'authorize' ? reply.code || '' : ''
}
function test(row?: Entry) {
  const body = row ? { id: row.id } : { title: sample.value, group: group.value, size: size.value }
  return run({ title: '', description: '', action: 'test', body })
}
const notes: Record<string, string> = {
  site: '订阅仅控制 RSS。站点地址、凭据、签到和刷流在原版维护。',
  users: '每个媒体账号只能分配一次。未绑定的账号使用片库精选。账号权限在原版维护。',
  tmdbcache: '只清理识别缓存，不删除媒体文件。最多显示 100 条搜索结果。',
  directorysync: '可单独开关目录监控。路径、重命名和整理方式在原版维护。',
  torrent_remove: '删种条件和文件保留策略在原版维护。',
  brushtask: '筛选条件、运行时段和任务开关在原版维护。',
  library: '按服务器当前权限检查目录。路径调整在原版维护。',
  filterrule: '可编辑优先级与匹配规则。测试使用已保存的规则组。',
  download_setting: '默认设置用于未指定下载方案的新任务。',
  subtitle: '字幕服务和访问凭据在原版维护。',
  notification: '测试可能向已配置的渠道发送通知。',
}
</script>
<template>
  <div class="mg-body">
    <p class="mg-note">{{ notes[key] || setting.description }}</p>
    <div v-if="searchable" class="mg-tools">
      <label class="mg-search mg-grow"
        ><Search /><input
          v-model="term"
          type="search"
          :placeholder="'搜索' + setting.title"
          :aria-label="'搜索' + setting.title"
      /></label>
      <div class="tabs">
        <button
          v-for="(name, i) in catalog
            ? ['默认', '倒序', key === 'filterrule' ? '优先级' : '状态']
            : ['默认', '倒序']"
          :key="name"
          :aria-pressed="order === i"
          @click="order = i"
        >
          {{ name }}
        </button>
      </div>
    </div>
    <form v-if="remote" class="mg-tools" @submit.prevent="search">
      <select v-if="browse" v-model="site" aria-label="浏览站点" @change="page = 0">
        <option value="">选择站点</option>
        <option v-for="s in data?.sites" :key="s.id" :value="s.id">{{ s.name }}</option>
      </select>
      <label class="mg-search mg-grow"
        ><Search /><input
          v-model="term"
          maxlength="100"
          type="search"
          placeholder="输入片名"
          aria-label="输入片名"
      /></label>
      <button class="alternate" :disabled="isFetching || (browse && !site)">搜索</button>
    </form>
    <div v-if="pending || failure || result" :class="['mg-alert', { warn: failure }]" role="status">
      {{ pending ? '正在处理…' : failure || result?.message }}
    </div>
    <Notice v-if="error || isPending" :busy="isPending" :error="error" @retry="refetch()" />
    <template v-else-if="data">
      <div v-if="session.admin && catalog && visible.length" class="mg-tools">
        <button class="link" @click="checked = selected.length === visible.length ? [] : visible.slice()">
          {{ selected.length === visible.length ? '取消全选' : '全选' }}
        </button>
        <template v-if="selected.length">
          <small>已选 {{ selected.length }}</small>
          <button v-if="key !== 'customwords'" class="alternate" @click="editSelection(selected)">
            {{ key === 'filterrule' && selected.length === 1 ? '编辑规则' : '设置优先级' }}
          </button>
          <template v-if="key !== 'filterrule'">
            <button
              v-for="on in [true, false]"
              :key="String(on)"
              class="alternate"
              :disabled="pending"
              @click="change(selected, on)"
            >
              {{ on ? '启用' : '停用' }}{{ key === 'site' ? '订阅' : '' }}
            </button>
          </template>
        </template>
      </div>
      <div v-if="key === 'tmdbcache'" class="mg-tools">
        <small class="mg-grow">共 {{ data.count }} 条</small
        ><button
          v-if="session.admin"
          class="alternate"
          :disabled="pending"
          @click="
            confirm = {
              title: '清理缓存',
              description: '将清理所有 TMDB 识别缓存，包括当前搜索之外的记录。后续识别需要重新查询。',
              action: 'clear',
            }
          "
        >
          清理全部缓存
        </button>
      </div>
      <form
        v-if="session.admin && ['customwords', 'filterrule'].includes(key)"
        class="mg-tools"
        @submit.prevent="test()"
      >
        <template v-if="key === 'filterrule'">
          <select v-model="group" aria-label="规则组" required>
            <option v-for="g in data.groups" :key="g.id" :value="g.id">
              {{ g.name }}{{ g.default ? ' · 默认' : '' }}
            </option>
          </select>
          <label class="mg-unit"
            ><input
              v-model.number="size"
              type="number"
              min="0"
              max="100000"
              step="any"
              required
              aria-label="大小（GB）"
            />GB</label
          >
        </template>
        <input
          v-model="sample"
          class="mg-grow"
          required
          maxlength="240"
          :placeholder="key === 'filterrule' ? '种子发布名' : '测试文件名'"
          aria-label="测试名称"
        />
        <button class="alternate" :disabled="pending">
          {{ key === 'filterrule' ? '测试规则' : '测试识别' }}
        </button>
      </form>
      <div v-for="(row, i) in visible" :key="row.id ?? i" class="mg-line">
        <input
          v-if="session.admin && catalog"
          v-model="checked"
          type="checkbox"
          :value="row"
          :aria-label="'选择' + row.name"
        />
        <div class="mg-grow">
          <strong>{{ row.name }}</strong
          ><small v-if="row.detail">{{ row.detail }}</small>
          <small v-if="key === 'directorysync'"
            >{{ row.enabled ? '监控中' : '已停用' }} · {{ row.rename ? '重命名' : '保留原名' }}</small
          >
          <small v-if="key === 'filterrule'"
            >{{ row.include ? '包含 ' + row.include : '' }}
            {{ row.exclude ? '排除 ' + row.exclude : '' }}</small
          >
          <small v-if="key === 'site'">优先级 {{ row.priority }}</small>
          <small v-if="key === 'statistics'"
            >上传 {{ bytes(row.up) }} · 下载 {{ bytes(row.down) }} · 做种 {{ row.seeds ?? '—' }}</small
          >
          <small v-if="browse">{{ bytes(row.size) }} · {{ row.seeds ?? '—' }} 人做种</small>
        </div>
        <button
          v-if="key === 'users'"
          class="link"
          :disabled="pending"
          @click="() => { assign = row; media = row.value }"
        >
          {{ row.value ? choices[row.value] || '绑定已失效' : '未绑定' }}<ChevronRight />
        </button>
        <span v-else-if="row.value" class="mg-value"
          >{{ key === 'statistics' ? '分享率 ' : '' }}{{ row.value }}</span
        >
        <RouterLink
          v-if="browse && allowed('资源搜索')"
          class="link"
          :to="{ path: '/resources', query: { q: row.name } }"
          >搜索资源</RouterLink
        >
        <template v-if="session.admin">
          <button v-if="key === 'site'" class="link" :disabled="pending" @click="test(row)">测试连接</button>
          <button v-if="['site', 'filterrule'].includes(key)" class="link" @click="editSelection([row])">
            编辑
          </button>
          <button
            v-if="['customwords', 'directorysync'].includes(key)"
            class="link"
            :disabled="pending"
            @click="change([row], !row.enabled)"
          >
            {{ row.enabled ? '停用' : '启用' }}
          </button>
          <button
            v-if="key === 'download_setting' && !row.enabled"
            class="link"
            :disabled="pending"
            @click="
              confirm = {
                title: '设为默认',
                description: '所有账号的新任务将默认使用「' + row.name + '」。',
                action: 'default',
                body: { id: row.id },
              }
            "
          >
            设为默认
          </button>
          <button
            v-if="key === 'notification'"
            class="link"
            :disabled="pending"
            @click="
              confirm = {
                title: '测试通知',
                description: '将测试「' + row.name + '」，接收人可能收到测试消息。',
                action: 'test',
                body: { id: row.id },
              }
            "
          >
            测试通知
          </button>
        </template>
      </div>
      <p v-if="!visible.length" class="mg-note">
        {{
          browse && !site
            ? data.sites?.length
              ? '选择站点以浏览最新资源。'
              : '暂无可浏览的站点。'
            : (searchable && term) || remote
              ? '没有匹配的记录。'
              : '暂无配置。'
        }}
      </p>
      <div v-if="browse && site" class="mg-tools">
        <button aria-label="上一页" :disabled="!page" @click="page--"><ChevronLeft /></button
        ><small>第 {{ page + 1 }} 页</small
        ><button aria-label="下一页" :disabled="!visible.length || page >= 500" @click="page++">
          <ChevronRight />
        </button>
      </div>
      <template v-if="key === 'downloader' && session.admin && data.storage">
        <h2>默认下载盘</h2>
        <p v-if="data.storage.unavailable" class="mg-note warn">无法读取下载盘，请检查 qBittorrent 连接。</p>
        <p v-else-if="!data.storage.active" class="mg-note">请先在原版配置当前下载盘。</p>
        <div v-for="disk in data.storage.disks" :key="disk.name" class="mg-line">
          <strong class="mg-grow">{{ disk.name }}</strong>
          <small>{{ disk.free == null ? '容量未知' : '可用 ' + bytes(disk.free) }}</small>
          <span v-if="data.storage.active === disk.name" class="mg-value">当前下载盘</span>
          <button
            v-else
            class="alternate"
            :disabled="pending || !data.storage.active || disk.free == null"
            @click="
              confirm = {
                title: '切换下载盘',
                description:
                  '将从「' +
                  data.storage.active +
                  '」切换到「' +
                  disk.name +
                  '」，同步修改 qBittorrent 默认目录、相关分类和下载规则。已有任务不搬迁。',
                action: 'disk',
                body: { disk: disk.name, version: data.storage.version },
              }
            "
          >
            设为默认
          </button>
        </div>
      </template>
      <div v-if="key === 'trakt'" class="mg-tools">
        <button
          v-if="data.connected"
          class="alternate"
          :disabled="pending"
          @click="
            confirm = {
              title: '解除授权',
              description: '全站将停止使用当前 Trakt 账号的推荐。',
              action: 'disconnect',
            }
          "
        >
          解除授权
        </button>
        <template v-else-if="activation">
          <a class="link" href="https://trakt.tv/activate" target="_blank" rel="noopener noreferrer"
            >打开 Trakt ↗</a
          ><strong>{{ activation }}</strong>
          <button
            class="primary"
            :disabled="pending"
            @click="
              confirm = {
                title: '完成授权',
                description: '连接的 Trakt 账号将供全站使用。',
                action: 'verify',
              }
            "
          >
            已输入设备码
          </button>
          <button class="link" @click="activation = ''">重新获取</button>
        </template>
        <button
          v-else-if="data.configured"
          class="primary"
          :disabled="pending"
          @click="
            confirm = {
              title: '获取设备码',
              description: '将向 Trakt 申请设备码。返回这里确认后才会完成连接。',
              action: 'authorize',
            }
          "
        >
          连接 Trakt
        </button>
        <small v-else>请先在原版配置 Trakt 客户端。</small>
      </div>
      <div class="mg-tools">
        <button
          v-if="session.admin && ['downloader', 'mediaserver', 'indexer'].includes(key)"
          class="primary"
          :disabled="pending"
          @click="test()"
        >
          测试连接
        </button>
        <button class="link" :disabled="isFetching || pending" @click="refetch()"><RefreshCw />刷新</button>
      </div>
    </template>
    <ResourceModal
      v-if="edit.length"
      :title="edit.length > 1 ? '设置优先级' : edit[0].name"
      @close="edit = []"
    >
      <form class="mg-dialog" @submit.prevent="change(edit)">
        <label
          >优先级<input v-model.number="priority" required type="number" min="0" max="99" step="1"
        /></label>
        <template v-if="key === 'filterrule' && edit.length === 1">
          <label>包含<textarea v-model="include" maxlength="4096" rows="3" /></label>
          <label>排除<textarea v-model="exclude" maxlength="4096" rows="3" /></label>
        </template>
        <p v-if="failure" class="mg-note warn">{{ failure }}</p>
        <div class="mg-tools">
          <button type="button" class="alternate" @click="edit = []">取消</button
          ><button class="primary" :disabled="pending">保存修改</button>
        </div>
      </form>
    </ResourceModal>
    <ResourceModal v-if="assign" title="分配观看账号" @close="assign = undefined">
      <form class="mg-dialog" @submit.prevent="bind">
        <label
          >{{ assign.name }} · {{ data?.kind
          }}<select v-model="media">
            <option value="">不绑定</option>
            <option v-if="assign.value && !choices[assign.value]" :value="assign.value" disabled>
              原绑定不可用
            </option>
            <option
              v-for="(name, id) in choices"
              :key="id"
              :value="id"
              :disabled="rows.some((r) => r !== assign && r.value === id)"
            >
              {{ name }}
            </option>
          </select></label
        >
        <p v-if="!Object.keys(choices).length" class="mg-note">未读取到可用媒体账号，请检查媒体服务器。</p>
        <p v-if="failure" class="mg-note warn">{{ failure }}</p>
        <div class="mg-tools">
          <button type="button" class="alternate" @click="assign = undefined">取消</button
          ><button class="primary" :disabled="pending || media === assign.value">保存修改</button>
        </div>
      </form>
    </ResourceModal>
    <ManagementConfirm v-if="confirm" :task="confirm" @cancel="confirm = undefined" @accept="apply()" />
  </div>
</template>
