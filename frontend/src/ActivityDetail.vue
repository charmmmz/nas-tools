<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  ArrowLeft,
  ArrowUpRight,
  ChevronLeft,
  Copy,
  Files,
  FolderInput,
  FolderOpen,
  Mail,
  MailOpen,
  Pause,
  Play,
  RefreshCw,
} from '@lucide/vue'
import { allowed, imageUrl, request, progress, type Film } from './api'
import { status, task, time, day, labels, volume, toolsLink, type Activity } from './activity'
import Poster from './Poster.vue'
import DownloadRing from './DownloadRing.vue'

const props = defineProps<{ item: Activity; marking: boolean; refresh: (item: Activity) => Promise<void> }>()
defineEmits<{ mark: [operation: string]; back: []; details:[film:Film] }>()
const film=computed<Film>(()=>({
  key:'activity:'+props.item.id, title:props.item.title, type:props.item.type, tmdbid:props.item.tmdbid,
  original_title:props.item.original_title, year:props.item.year, episode:props.item.episode,
  image:props.item.image, backdrop:props.item.backdrop,
}))
const pane = ref<'log' | 'files' | 'review'>('log')
const failed = ref(false)
const pending = ref(false)
const message = ref('')
const error = ref('')
const stage = computed(() => props.item.state)
const timeline = computed(() => {
  const events = props.item.events
  const acknowledged = events.some((e) => ['running', 'awaiting', 'queued', 'paused'].includes(e.kind))
  return acknowledged ? events.filter((e) => e.kind !== 'submitted') : events
})
const picture = computed(() => !failed.value && imageUrl(props.item.backdrop))
const action = computed(() => {
  if (allowed('下载管理')) {
    if (stage.value === 'running' || stage.value === 'queued') return 'pause'
    if (stage.value === 'paused' || stage.value === 'awaiting') return 'resume'
  }
  if (allowed('媒体整理') && stage.value === 'complete' && !props.item.delivery) return 'organize'
  if (allowed('我的媒体库') && stage.value === 'sorted') return 'sync'
  return ''
})
const icons = { pause: Pause, resume: Play, organize: FolderInput, sync: RefreshCw }
const markLabel = computed(() => (props.item.unread ? '标为已读' : '标为未读'))
const origin = computed(() =>
  props.item.directory ? '目录整理' : props.item.shared ? '共享订阅' : props.item.subscription ? '订阅' : '手动添加',
)
const info = computed(() => {
  const f = props.item
  const live = f.live
  if (stage.value === 'ready') return [f.events[0].detail, f.type === 'MOV' ? '电影' : '剧集'].join(' · ')
  if (stage.value === 'complete') return f.delivery === 'save' ? '仅下载，文件保留在下载目录' : f.delivery === 'link' ? '等待自动硬链接到片库' : '等待整理'
  if (stage.value === 'awaiting') return '已添加到下载器，等待开始'
  if (stage.value === 'sorted') return '等待媒体库同步'
  if (stage.value === 'missing') return '任务已离开队列，完成状态待核对'
  if (stage.value === 'unlinked') return '下载器未返回可核对的任务编号'
  if (stage.value === 'download_error') return '请在下载管理核对任务'
  if (stage.value === 'running' && live)
    return Date.now() / 1000 - live.at > 60 ? '等待下载器更新' : volume(live.speed) + '/s'
  return f.events[0].detail || origin.value
})
const spec = computed(() =>
  [props.item.episode || props.item.year, props.item.resolution, props.item.effect, props.item.size].filter(
    Boolean,
  ),
)
watch(
  () => props.item.revision,
  () => {
    pane.value = 'log'
    message.value = ''
    error.value = ''
  },
)
async function send(operation: string) {
  if (pending.value) return
  pending.value = true
  error.value = message.value = ''
  const item = props.item
  try {
    await request('activity/action', undefined, { operation, id: item.id, revision: item.revision })
    message.value =
      operation === 'sync'
        ? '已请求同步，等待媒体服务器确认'
        : operation === 'keep'
          ? '已保留两个版本'
          : '已提交，等待状态更新'
    pane.value = 'log'
  } catch (e) {
    error.value = (e as Error).message
  }
  try {
    await props.refresh(item)
  } catch {
    error.value = '状态刷新失败，请稍后核对'
  } finally {
    pending.value = false
  }
}
</script>
<template>
  <aside class="detail" aria-label="任务详情">
    <div class="phone">
      <button @click="$emit('back')"><ChevronLeft />动态</button>
      <button
        :aria-label="markLabel"
        :disabled="marking"
        @click="$emit('mark', item.unread ? 'read' : 'unread')"
      >
        <MailOpen v-if="item.unread" /><Mail v-else />
      </button>
    </div>
    <div class="picture" :class="{ soft: !picture }">
      <img v-if="picture" :src="picture" alt="" @error="failed = true" class="backdrop" />
      <template v-else>
        <Poster class="blur" :src="item.image" />
        <Poster class="art-print" :src="item.image" />
      </template>
      <div class="caption">
        <em v-if="item.original_title && item.original_title !== item.title">{{ item.original_title }}</em>
        <h2>
          <button v-if="item.tmdbid" class="film-link" :aria-label="item.title+' 影片详情'" @click="$emit('details',film)">{{item.title}} <ArrowUpRight/></button>
          <template v-else>{{ item.title }}</template>
        </h2>
        <div class="film-spec">
          <span>{{ spec.slice(0, 2).join(' · ') }}</span>
          <span v-if="spec.length > 2">{{ spec.slice(2).join(' · ') }}</span>
        </div>
      </div>
      <button
        class="mail"
        :aria-label="markLabel"
        :title="markLabel"
        :disabled="marking"
        @click="$emit('mark', item.unread ? 'read' : 'unread')"
      >
        <MailOpen v-if="item.unread" /><Mail v-else />
      </button>
    </div>
    <div class="headline">
      <div>
        <div class="now" :class="status[stage][2]">
          <DownloadRing v-if="stage === 'running' && item.live" :task="task(item)" />
          <component v-else :is="status[stage][1]" />
          {{ status[stage][0]
          }}<span v-if="stage === 'running' && item.live">{{ progress(item.live.progress) }}%</span>
        </div>
        <small>{{ info }}</small>
      </div>
      <button class="pill secondary" v-if="pane !== 'log'" @click="pane = 'log'">
        <ArrowLeft />任务记录
      </button>
      <button class="pill" v-else-if="action" :disabled="pending" @click="send(action)">
        <component :is="icons[action]" />{{ stage === 'awaiting' ? '开始下载' : labels[action] }}
      </button>
      <button v-else-if="item.conflict && stage === 'conflict'" class="pill" @click="pane = 'review'">
        <Files />核对文件
      </button>
      <button v-else-if="item.files?.length" class="pill" @click="pane = 'files'">
        <FolderOpen />查看文件
      </button>
      <RouterLink
        v-else-if="status[stage][2] === 'issue' && (allowed('媒体整理') || allowed('下载管理'))"
        class="pill"
        :to="toolsLink"
        >任务与文件</RouterLink
      >
    </div>
    <p class="error" role="alert" v-if="error">{{ error }}</p>
    <p role="status" v-else-if="message">{{ message }}</p>
    <section v-if="pane === 'log'">
      <div class="subhead">
        <h3>任务记录</h3>
        <small>{{ origin }} · {{ day(item.events[0].time) }}</small>
      </div>
      <div v-for="(e, n) in timeline" :key="item.revision - n" class="step">
        <div class="node" :class="n === 0 ? status[e.kind][2] : ''">
          <DownloadRing v-if="!n && e.kind === 'running' && item.live" :task="task(item)" />
          <component v-else :is="status[e.kind][1]" />
        </div>
        <div>
          {{ e.kind === 'awaiting' ? '等待开始' : n && e.kind === 'running' ? '开始下载' : status[e.kind][0]
          }}<small v-if="e.detail">{{ e.detail }}</small>
        </div>
        <time :title="new Date(e.time * 1000).toLocaleString()"
          >{{ day(e.time) !== day(item.events[0].time) ? day(e.time) + ' ' : '' }}{{ time(e.time) }}</time
        >
      </div>
    </section>
    <section v-else-if="pane === 'files'">
      <div class="subhead"><h3>文件信息</h3></div>
      <dl>
        <div v-for="file in item.files" :key="file">
          <dt>文件名</dt>
          <dd>{{ file }}</dd>
        </div>
        <div>
          <dt>来源</dt>
          <dd>{{ origin }}</dd>
        </div>
        <div>
          <dt>下载器</dt>
          <dd>{{ item.client || '未知' }}</dd>
        </div>
        <div v-if="stage === 'ready'">
          <dt>入库时间</dt>
          <dd>{{ new Date(item.events[0].time * 1000).toLocaleString() }}</dd>
        </div>
      </dl>
    </section>
    <section v-else-if="item.conflict">
      <div class="subhead"><h3>文件重名</h3></div>
      <dl>
        <div>
          <dt>原文件</dt>
          <dd>{{ item.conflict.old }} · {{ volume(item.conflict.oldSize) }}</dd>
        </div>
        <div>
          <dt>新版本</dt>
          <dd>{{ item.conflict.new }} · {{ volume(item.conflict.newSize) }}</dd>
        </div>
      </dl>
      <p>保留原文件，用硬链接另存新版本。</p>
      <div class="choice">
        <button class="pill secondary" :disabled="pending" @click="pane = 'log'">取消</button>
        <button class="pill" :disabled="pending" @click="send('keep')"><Copy />保留两个版本</button>
      </div>
    </section>
  </aside>
</template>
<style scoped>
.detail {
  min-width: 0;
  container: detail/inline-size;
  position: sticky;
  top: 116px;
}
.phone {
  display: none;
}
.picture {
  position: relative;
  isolation: isolate;
  display: flex;
  align-items: end;
  min-height: clamp(204px, 48cqw, 352px);
  background: #202322;
  color: #fffdf6;
  border-radius: 13px;
  overflow: hidden;
}
.picture:after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -2;
  background:
    linear-gradient(16deg, #101110ee 0%, #11120f99 36%, transparent 73%),
    linear-gradient(0deg, #14151488, transparent 55%);
}
.backdrop,
.blur {
  width: 100%;
  height: 100%;
  position: absolute;
  inset: 0;
  z-index: -3;
  object-position: 50% 25%;
}
.blur {
  filter: blur(26px) brightness(0.74);
  transform: scale(1.35);
}
.art-print {
  position: absolute;
  right: 6%;
  top: 11%;
  height: 78%;
  width: auto;
  max-width: 33%;
  aspect-ratio: 2/3;
  box-shadow: 0 7px 26px #0004;
  border-radius: 7px;
  z-index: -1;
}
.caption {
  padding: clamp(18px, 5cqw, 32px);
  text-shadow: 0 1px 9px #0003;
  max-width: 100%;
  padding-top: 60px;
}
.soft .caption {
  max-width: 62%;
}
.caption h2 {
  font-size: clamp(30px, 8cqw, 54px);
  line-height: 1.18;
}
.caption .film-link { color:inherit; font:inherit; text-align:left; display:inline; overflow-wrap:anywhere }
.caption .film-link svg { vertical-align:middle }
.caption em {
  display: block;
  font:
    italic 400 clamp(16px, 3.9cqw, 26px) / 1.25 Georgia,
    'Iowan Old Style',
    serif;
  margin-bottom: 5px;
}
.film-spec {
  display: flex;
  gap: 2px 7px;
  flex-wrap: wrap;
  font-size: 13px;
  margin-top: 10px;
}
.film-spec span + span:before {
  content: '·';
  margin-right: 7px;
}
.mail {
  position: absolute;
  top: 13px;
  right: 13px;
  background: #131514ad;
  color: #fffdf8;
  backdrop-filter: blur(12px);
  width: 36px;
  height: 36px;
  border-radius: 50%;
}
.soft .mail {
  left: 14px;
  right: auto;
}
.mail:hover {
  background: #171716de;
}
.mail svg {
  width: 16px;
}
.headline,
.subhead,
.choice {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.headline {
  padding: 19px 0;
  border-bottom: 1px solid var(--line);
}
.now {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 16px;
  font-weight: 560;
  --ring-size: 18px;
}
.headline small {
  display: block;
  margin-top: 4px;
}
.pill {
  min-height: 37px;
  padding: 0 15px;
  flex: none;
  border-radius: 24px;
  background: var(--ink);
  color: var(--paper);
  font-size: 13px;
  font-weight: 550;
}
.pill.secondary {
  background: var(--wash);
  color: var(--ink);
}
.pill:hover {
  opacity: 0.86;
}
.pill svg {
  width: 16px;
}
.subhead {
  margin: 16px 0 10px;
  min-height: 37px;
}
.subhead h3 {
  font:
    600 15px/1.4 'Helvetica Neue',
    Arial,
    sans-serif;
  letter-spacing: 0;
}
.subhead small,
time {
  font-size: 12px;
  color: var(--quiet);
}
.step {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: start;
  position: relative;
  min-height: 50px;
  line-height: 22px;
  padding: 6px 0 8px;
  color: var(--muted);
  font-size: 14px;
}
.step:not(:last-child):before {
  content: '';
  position: absolute;
  left: 10.5px;
  top: 29px;
  bottom: -6px;
  border-left: 1px solid var(--line);
}
.node {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  color: var(--quiet);
}
.node svg {
  width: 17px;
  height: 17px;
}
.green svg {
  color: var(--green);
}
.blue svg {
  color: var(--blue);
}
.saved svg {
  color: var(--signal);
}
.issue {
  color: var(--issue);
}
.step small {
  font-size: 12.5px;
  display: inline-block;
  margin-left: 10px;
}
.subhead + .step {
  color: var(--ink);
}
dl {
  margin: 0;
}
dl div {
  display: grid;
  grid-template-columns: 70px 1fr;
  gap: 12px;
  font-size: 13px;
  padding: 11px 0;
  border-bottom: 1px solid var(--line);
}
dt {
  color: var(--quiet);
}
dd {
  margin: 0;
}
.choice {
  justify-content: end;
  margin-top: 18px;
  flex-wrap: wrap;
}
p {
  font-size: 13px;
  color: var(--quiet);
  margin-top: 12px;
}
p.error {
  color: var(--issue);
}
@container detail (max-width:430px) {
  .step small {
    display: block;
    margin-left: 0;
    line-height: 18px;
  }
  .step {
    min-height: 54px;
    gap: 9px;
  }
  .headline {
    gap: 8px;
    padding-block: 15px;
  }
  .headline small,
  .film-spec {
    font-size: 12px;
  }
  .soft .film-spec {
    display: grid;
  }
  .soft .film-spec span + span:before {
    content: none;
    margin: 0;
  }
  .picture {
    min-height: 191px;
  }
  .pill {
    padding: 0 12px;
  }
}
@media (max-width: 800px) {
  .detail {
    position: static;
    max-width: 540px;
    margin: auto;
  }
  .phone {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin: -10px 0 7px;
  }
  .phone button {
    min-height: 44px;
    min-width: 44px;
    color: var(--quiet);
  }
  .mail {
    display: none;
  }
  .subhead {
    margin: 11px 0 5px;
  }
}
@media (max-height: 820px) {
  .detail {
    position: static;
  }
}
@media (pointer: coarse) {
  .pill,
  .mail {
    min-height: 44px;
    min-width: 44px;
  }
}
</style>
