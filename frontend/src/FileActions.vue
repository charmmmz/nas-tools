<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import { ref, watch } from 'vue'
import { request } from './api'
import ResourceModal from './ResourceModal.vue'
import { HardDrive, Link2, Trash2, ChevronRight } from '@lucide/vue'
type Link = { path: string; name: string; library: boolean; ticket?: string; subtitles: string[] }
type Result = {
  moves?: { source: string; target: string; conflict: boolean }[]
  items?: Link[]
  count?: number
  partial?: boolean
  paths?: string[]
  ticket?: string
  message?: string
}
const props = defineProps<{
  ids?: number[]
  unknown?: boolean
  reviews?: { id: number; revision: number }[]
  source?: string
  file?: string
  folder?: boolean
}>()
const emit = defineEmits<{ updated: [] }>()
const renameSubs = ref(true)
const mode = ref(props.unknown ? 'unknown' : 'del_dest'),
  open = ref(false),
  busy = ref(false),
  error = ref(''),
  info = ref<Result>(),
  selected = ref<Link>(),
  preview = ref<Result>(),
  name = ref(''),
  ack = ref(false)
function reset() {
  ack.value = false
  info.value = undefined
  selected.value = undefined
  preview.value = undefined
  error.value = ''
}
watch(mode, reset)
watch(
  () => props.ids,
  () => {
    if (!busy.value) {
      open.value = false
      reset()
    }
  },
)
async function act(operation: string) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const r = await request<Result>('files/' + operation, undefined, {
      source: props.source,
      key: props.file,
      ids: props.ids,
      reviews: props.reviews,
      mode: mode.value,
      ticket: operation === 'rename' ? preview.value?.ticket : selected.value?.ticket || info.value?.ticket,
      path: selected.value?.path,
      name: name.value,
      subtitles: renameSubs.value,
    })
    if (operation === 'rename-preview') {
      preview.value = r
      return
    }
    if (operation === 'remove' || operation === 'rename') {
      reset()
      emit('updated')
    }
    info.value = r
  } catch (e) {
    if (operation === 'rename-preview' || operation === 'rename') preview.value = undefined
    else reset()
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
function start() {
  reset()
  open.value = true
  if (props.file) void act('links')
  else if (props.unknown) void act('remove-preview')
}
</script>
<template>
  <button class="link" @click="start">
    <Link2 v-if="file" /><Trash2 v-else />{{
      file ? (folder ? '查询本目录硬链接' : '硬链接') : unknown ? '清理记录' : '删除文件'
    }}
  </button>
  <ResourceModal
    v-if="open"
    :title="file ? '文件与硬链接' : unknown ? '清理未识别记录' : '删除文件与整理记录'"
    @close="!busy && (open = false)"
  >
    <div class="mg-dialog file-action">
      <p v-if="busy"><LoadingStatus label="正在核对文件" /></p>
      <p v-else-if="info?.message">{{ info.message }}</p>
      <template v-else-if="file">
        <section v-if="selected && preview?.moves" aria-label="核对重命名">
          <h3>核对 {{ preview.moves.length }} 个文件</h3>
          <p>仅修改片库文件名，保留下载源、做种路径和整理记录。</p>
          <div v-for="(move, i) in preview.moves" :key="move.source" class="r9-box rename-pair">
            <strong>{{ i ? '字幕' : '视频' }}</strong>
            <span v-if="move.conflict" role="alert">目标已存在</span>
            <small>原路径</small><span>{{ move.source }}</span> <small>新路径</small
            ><span>{{ move.target }}</span>
          </div>
          <p v-if="!preview.ticket" role="alert">存在同名文件，未执行重命名。请修改文件名后再预览。</p>
          <div class="r9-line">
            <button class="link" @click="preview = undefined">修改文件名</button>
            <button class="primary" :disabled="!preview.ticket" @click="act('rename')">确认重命名</button>
          </div>
        </section>
        <form v-else-if="selected" @submit.prevent="act('rename-preview')">
          <small>{{ selected.path }}</small>
          <label>片库文件名<input v-model.trim="name" required /></label>
          <label v-if="selected.subtitles.length"
            ><input type="checkbox" v-model="renameSubs" />同步重命名
            {{ selected.subtitles.length }} 个关联字幕</label
          >
          <p>只改片库路径，下载源和历史记录保留原名。</p>
          <button class="link" type="button" @click="selected = undefined">返回</button>
          <button class="primary" :disabled="!name || name === selected.name">预览重命名</button>
        </form>
        <template v-else-if="info">
          <p>
            找到 {{ info.items?.length }} / {{ info.count }} 个路径{{
              info.partial ? ' · 仅列出扫描范围内可确认的路径' : ''
            }}
          </p>
          <div v-for="r in info.items" :key="r.path" class="r9-box">
            <strong><HardDrive /> {{ r.library ? '片库' : '下载或监控目录' }}</strong>
            <p>{{ r.path }}</p>
            <small v-if="r.subtitles.length">字幕 · {{ r.subtitles.join('、') }}</small>
            <button
              class="link"
              v-if="r.ticket"
              @click="
                () => {
                  selected = r
                  renameSubs = true
                  name = r.name
                }
              "
            >
              重命名<ChevronRight />
            </button>
          </div>
        </template>
      </template>
      <template v-else>
        <p>
          {{ ids?.length }} 条记录 ·
          {{
            unknown ? '只移除待处理记录，保留磁盘上的文件。' : '确认后将同时移除对应整理记录，操作无法撤销。'
          }}
        </p>
        <select v-if="!unknown" v-model="mode" aria-label="范围">
          <option value="del_dest">只删片库文件</option>
          <option value="del_source">只删下载源</option>
          <option value="del_all">删除两端文件</option>
        </select>
        <template v-if="info?.paths">
          <p v-for="p in info.paths" :key="p">{{ p }}</p>
          <label><input type="checkbox" v-model="ack" /> 已核对{{ unknown ? '记录' : '全部文件路径' }}</label>
          <button class="alternate" :disabled="!ack" @click="act('remove')">
            {{ unknown ? '确认清理记录' : '永久删除所列文件' }}
          </button>
        </template>
        <button class="alternate" v-else @click="act('remove-preview')">预览范围</button>
      </template>
      <p v-if="error" role="alert">{{ error }}</p>
    </div>
  </ResourceModal>
</template>
<style scoped>
.file-action {
  display: grid;
  gap: 14px;
  overflow-wrap: anywhere;
}
.rename-pair {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 8px 12px;
  margin: 12px 0;
}
.rename-pair small {
  grid-column: 1;
}
.rename-pair span {
  min-width: 0;
  overflow-wrap: anywhere;
}
.rename-pair span[role='alert'] {
  color: var(--signal);
}
.file-action input:not([type='checkbox']),
.file-action select {
  display: block;
  width: 100%;
  padding: 10px;
  background: transparent;
  color: inherit;
  border: 1px solid #8886;
  border-radius: 9px;
  margin: 12px 0;
}
.file-action svg {
  width: 17px;
  vertical-align: middle;
}
</style>
