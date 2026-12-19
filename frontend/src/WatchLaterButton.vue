<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Check, CircleCheck, CirclePlay, ListVideo, Plus, RefreshCw } from '@lucide/vue'
import type { Film } from './api'
import { useWatchLater } from './watchLater'
import {
  addRequest,
  modes,
  queuedFor,
  removeRequest,
  undoCandidate,
  type WatchEntry,
  type WatchPanel,
} from './watchLaterModel'
import WatchLaterDialog from './WatchLaterDialog.vue'

const props = defineProps<{ film: Film; season?: number; number?: number; onTicket?: boolean }>()
const { state, busy, submit, refresh, error, readError, loading } = useWatchLater()
const entries = computed(() => (state.value?.enabled ? queuedFor(state.value.items, props.film) : []))
const playing = computed(() => !!props.film.progress_percent && props.film.type !== 'TV')
const label = computed(() =>
  readError.value ? '重试' : entries.value.length ? (props.onTicket ? '已加入待播' : '已加入')
    : playing.value ? '续播中' : props.onTicket ? '加入待播' : '待播',
)
const hint = computed(() => {
  if (readError.value) return '重新读取待播'
  if (!props.film.item_id) return '请从片库选择具体版本'
  if (entries.value.length) return '管理待播'
  if (playing.value) return '已在继续观看中'
  if (!state.value?.enabled) return '查看待播设置'
  return '加入待播 · ' + modes[state.value.mode] + '，右键或长按更换方式'
})
const panel = ref<{ start: WatchPanel; revision: string }>()
const notice = ref('')
const undo = ref<WatchEntry>()
let held: ReturnType<typeof setTimeout> | undefined
let dismiss: ReturnType<typeof setTimeout> | undefined
let suppress = 0
let point: { x: number; y: number } | undefined
function cancelPress() {
  clearTimeout(held)
  point = undefined
}
function clear() {
  clearTimeout(dismiss)
  notice.value = ''
  undo.value = undefined
}
function success(message: string, added?: WatchEntry) {
  clear()
  panel.value = undefined
  notice.value = message
  undo.value = added
  dismiss = setTimeout(clear, added ? 6000 : 3200)
}
function show(start: WatchPanel) {
  const before = state.value
  if (busy.value || panel.value) return
  if (!before) {
    if (readError.value) void refresh()
    return
  }
  if (!props.film.item_id) {
    success('请从片库选择具体版本')
    return
  }
  clear()
  error.value = ''
  panel.value = { start, revision: before.revision }
}
function openOnce() {
  cancelPress()
  show(entries.value.length ? 'manage' : 'once')
}
function hold(e: PointerEvent) {
  if (e.button !== 0 || !e.isPrimary || e.pointerType === 'mouse') return
  cancelPress()
  point = { x: e.clientX, y: e.clientY }
  held = setTimeout(() => {
    suppress = Date.now() + 800
    openOnce()
  }, 500)
}
function move(e: PointerEvent) {
  if (point && Math.hypot(e.clientX - point.x, e.clientY - point.y) > 10) cancelPress()
}
function keyboard(e: KeyboardEvent) {
  if ((e.key === 'F10' && e.shiftKey) || e.key === 'ContextMenu') {
    e.preventDefault()
    e.stopPropagation()
    openOnce()
  }
}
async function activate() {
  cancelPress()
  if (Date.now() < suppress || busy.value || panel.value) return
  const before = state.value
  if (readError.value) {
    await refresh()
    return
  }
  if (!before) return
  if (entries.value.length) {
    show('manage')
    return
  }
  if (
    !props.film.item_id ||
    !before.enabled ||
    playing.value ||
    (before.mode === 'plugin' && !before.available)
  ) {
    show('once')
    return
  }
  if (before.mode === 'plugin' && props.film.type === 'TV') {
    show('episode')
    return
  }
  const change = addRequest(props.film, before.mode)
  if (!change) return
  const key = props.film.item_id
  const after = await submit(change, before.revision)
  if (after && props.film.item_id === key)
    success(after.added ? '已加入待播' : '已在待播中', undoCandidate(before, after, change))
}
async function revert() {
  const entry = undo.value
  const before = state.value
  if (!before || !entry || busy.value) return
  clear()
  if (!entries.value.some((e) => e.entry_id === entry.entry_id && e.mode === entry.mode)) {
    success('这条记录已更新')
    return
  }
  if (await submit(removeRequest(entry), before.revision)) success('已撤销加入')
}
watch(
  () => props.film.item_id,
  () => {
    cancelPress()
    clear()
    error.value = ''
    panel.value = undefined
  },
)
watch(() => state.value?.revision, clear)
onBeforeUnmount(() => {
  cancelPress()
  clear()
})
</script>

<template>
  <button
    type="button"
    class="film-queue"
    :title="hint"
    :aria-label="readError ? '重新读取待播' : label"
    :aria-pressed="!!entries.length"
    :disabled="busy || (!state && loading)"
    aria-keyshortcuts="Shift+F10"
    @click.stop="activate"
    @contextmenu.stop.prevent="openOnce"
    @pointerdown="hold"
    @pointermove="move"
    @pointerup="cancelPress"
    @pointercancel="cancelPress"
    @pointerleave="cancelPress"
    @keydown="keyboard"
  >
    <RefreshCw v-if="readError" aria-hidden="true" />
    <Check v-else-if="onTicket && entries.length" aria-hidden="true" />
    <CircleCheck v-else-if="entries.length" aria-hidden="true" />
    <CirclePlay v-else-if="playing" aria-hidden="true" />
    <Plus v-else-if="onTicket" aria-hidden="true" />
    <ListVideo v-else aria-hidden="true" />
    {{ label }}
  </button>
  <div v-if="notice" role="status" class="queue-toast">
    {{ notice }} <button v-if="undo" :disabled="busy" @click="revert">撤销</button>
  </div>
  <span v-if="error || readError" class="fd-warning" role="alert">{{ error || readError?.message }}</span>
  <WatchLaterDialog
    v-if="panel"
    v-bind="panel"
    :film="film"
    :season="season"
    :number="number"
    @close="panel = undefined"
    @done="success"
  />
</template>

<style scoped>
.film-queue {
  -webkit-touch-callout: none;
  -webkit-user-select: none;
  user-select: none;
}
.queue-toast {
  position: absolute;
  left: 50%;
  bottom: calc(100% + 4px);
  transform: translateX(-50%);
  z-index: 3;
  max-width: 100%;
  width: max-content;
  padding: 4px 14px;
  min-height: 42px;
  display: flex;
  align-items: center;
  gap: 12px;
  border-radius: 14px;
  background: var(--ink);
  color: var(--paper);
  font-size: 14px;
  box-shadow: 0 5px 22px #0002;
}
.queue-toast button {
  min-height: 36px;
  white-space: nowrap;
  text-decoration: underline;
  text-underline-offset: 4px;
}
</style>
