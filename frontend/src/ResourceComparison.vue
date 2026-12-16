<script setup lang="ts">
import InlineReveal from './InlineReveal.vue'
import { computed, ref, onMounted, onUnmounted } from 'vue'
import {
  ArrowLeft,
  ArrowLeftRight,
  ArrowRight,
  Check,
  ChevronDown,
  CircleCheck,
  Columns3,
  Equal,
  FileText,
  Star,
} from '@lucide/vue'
import { labels, bytes, unknown, type Field, type Candidate, type Delta } from './resourceScore'
import { allowed } from './api'
import type { Shelf } from './resourceData'
import ResourceGrade from './ResourceGrade.vue'
import ResourceField from './ResourceField.vue'
const props = defineProps<{
  items: Candidate[]
  active: Candidate
  best?: number
  shelf: Shelf
  upgrade?: boolean
  changes?: Record<number, Partial<Record<Field, Delta>>>
}>()
const emit = defineEmits<{
  pick: [id: number]
  score: [id: number]
  change: []
  back: []
  retry: []
  next: []
}>()
const version = defineModel<number>('version', { required: true })
const narrow = window.matchMedia('(max-width: 800px)')
const phone = ref(narrow.matches)
function resize() {
  phone.value = narrow.matches
}
onMounted(() => narrow.addEventListener('change', resize))
onUnmounted(() => narrow.removeEventListener('change', resize))
const diff = ref(false)
const names = ref(false)
const columns = computed(() => (phone.value ? [props.active] : props.items))
const pair = computed(() => columns.value.length === 2)
const comparable = computed(() => pair.value || !!props.shelf.specs)
const fields = Object.keys(labels) as Field[]
const visible = computed(() => {
  const [first, second] = columns.value
  const other = second?.specs || props.shelf.specs
  if (!diff.value || !other) return fields
  return fields.filter(
    (k) =>
      first.specs[k] !== other[k] ||
      (props.upgrade && (first.specs[k] === unknown || first.specs[k] !== props.shelf.specs?.[k])),
  )
})
const maxSize = computed(() =>
  Math.max(1, bytes(props.shelf.specs?.size || ''), ...columns.value.map((c) => c.volume)),
)
</script>
<template>
  <div class="rc-toolbar">
    <strong v-if="upgrade">版本对照</strong>
    <button v-else @click="emit('back')"><ArrowLeft />{{ phone ? '返回结果' : '返回资源结果' }}</button>
    <div>
      <button v-if="comparable" class="rc-switch" role="switch" :aria-checked="diff" @click="diff = !diff">
        {{ pair && !upgrade ? '只看候选差异' : '只看差异' }}<i />
      </button>
      <button @click="emit('change')"><ArrowLeftRight />{{ phone ? '换选' : '更换候选' }}</button>
    </div>
  </div>
  <div v-if="phone && items.length > 1" class="pair" role="group" aria-label="选择与片库对比的版本">
    <button v-for="c in items" :key="c.id" :aria-pressed="c.id === active.id" @click="emit('pick', c.id)">
      <i class="rc-radio"><Check v-if="c.id === active.id" /></i>{{ c.short
      }}{{ items[0].short === items[1].short ? ' · ' + c.specs.size : '' }}
    </button>
  </div>
  <div v-if="shelf.versions.length > 1" class="version">
    <label
      >库内版本<select aria-label="库内版本" v-model="version">
        <option v-for="(v, index) in shelf.versions" :key="index" :value="index">
          {{ index + 1 }} · {{ v.resolution }} {{ v.size }} {{ v.file }}
        </option>
      </select></label
    >
  </div>
  <table aria-label="版本比较">
    <caption>
      候选规格来自发布标注，入库后以媒体流为准。
    </caption>
    <colgroup>
      <col class="legend" />
      <col />
      <col v-for="c in columns" :key="c.id" :class="{ live: c.id === active.id }" />
    </colgroup>
    <thead>
      <tr>
        <th><Columns3 />版本</th>
        <th>
          <div class="shelf">
            <div>
              <strong
                >库内{{ shelf.specs && shelf.specs.res !== unknown ? ' ' + shelf.specs.res : '版本' }}</strong
              >
              <small
                >{{ shelf.status || shelf.server }}{{ shelf.inferred ? ' · 推断 ' + shelf.inferred : '' }}
                <button v-if="shelf.failed" class="accent" @click="emit('retry')">重试</button></small
              >
            </div>
            <CircleCheck v-if="shelf.specs" aria-label="已入库" />
          </div>
        </th>
        <th v-for="c in columns" :key="c.id" :class="{ chosen: c.id === active.id }">
          <button
            :aria-pressed="c.id === active.id"
            :aria-label="'选用 ' + c.title"
            class="pick"
            @click="emit('pick', c.id)"
          >
            <span
              ><strong>{{ phone ? c.short : c.title }}</strong
              ><small>{{ c.specs.site }} · {{ c.specs.size }}</small></span
            >
            <i class="rc-radio" v-if="!phone"><Check v-if="c.id === active.id" /></i>
          </button>
        </th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row"><Star />推荐分</th>
        <td class="muted">{{ shelf.specs ? '当前版本' : '—' }}</td>
        <td v-for="c in columns" :key="c.id">
          <ResourceGrade :item="c" :best="best" @click="emit('score', c.id)" />
        </td>
      </tr>
      <tr v-for="k in visible" :key="k">
        <th scope="row"><ResourceField :field="k" /></th>
        <td :class="{ muted: !shelf.specs || shelf.specs[k] === unknown }">
          {{ shelf.specs?.[k] || '—' }}
          <div v-if="k === 'size' && shelf.specs && bytes(shelf.specs.size)" class="track">
            <i :style="{ width: (100 * bytes(shelf.specs.size)) / maxSize + '%' }" />
          </div>
        </td>
        <td
          v-for="c in columns"
          :key="c.id"
          :class="[{ muted: c.specs[k] === unknown }, changes?.[c.id]?.[k]]"
        >
          {{ c.specs[k] }}
          <span v-if="changes?.[c.id]?.[k] === 'up'" aria-label="提升"> ↑</span>
          <span v-else-if="changes?.[c.id]?.[k] === 'down'" aria-label="降低"> ↓</span>
          <div v-if="k === 'size' && c.volume" class="track">
            <i :style="{ width: (100 * c.volume) / maxSize + '%' }" />
          </div>
        </td>
      </tr>
      <tr class="original" :aria-hidden="!names">
        <th scope="row">
          <InlineReveal :open="names"><div class="release-text"><FileText />{{ phone ? '原名' : '文件与发布名' }}</div></InlineReveal>
        </th>
        <td><InlineReveal :open="names"><div class="release-text">{{ shelf.file || '—' }}</div></InlineReveal></td>
        <td v-for="c in columns" :key="c.id">
          <InlineReveal :open="names"><div class="release-text">{{ c.row.torrent_name }}</div></InlineReveal>
        </td>
      </tr>
    </tbody>
  </table>
  <div class="summary" v-if="visible.length < fields.length">
    <Equal />已隐藏 {{ fields.length - visible.length }} 项相同规格
  </div>
  <slot />
  <div class="rc-actions">
    <button class="inline-toggle" :aria-expanded="names" @click="names = !names">
      <FileText />{{ names ? '收起发布名' : phone ? '发布名' : '完整发布名'
      }}<ChevronDown />
    </button>
    <div v-if="!phone" class="selected">{{ active.title }}　{{ active.specs.size }}</div>
    <button
      v-if="allowed('下载管理') && active.row.available !== false"
      class="rc-main"
      :aria-label="'下一步 ' + active.title + '，确认下载'"
      @click="emit('next')"
    >
      {{ phone ? active.specs.size + ' · ' : '' }}下一步<ArrowRight />
    </button>
    <small v-else>{{ allowed('下载管理') ? '缺少下载地址' : '仅查看 · 无下载权限' }}</small>
  </div>
</template>

<style scoped>
.up {
  color: light-dark(#176b4b, #8edab2);
  font-weight: 550;
}
.down {
  color: var(--signal);
}
caption {
  text-align: left;
  color: var(--quiet);
  font-size: 12px;
  padding-block: 6px 12px;
}
td {
  white-space: pre-line;
}

table {
  width: 100%;
  table-layout: fixed;
  border-collapse: collapse;
  text-align: left;
  font-size: 14px;
  line-height: 1.4;
}
.legend {
  width: 16%;
}
th,
td {
  padding: 7px clamp(10px, 1.35vw, 23px);
  border-block: 1px solid var(--line);
  height: 40px;
  font-weight: 450;
  overflow-wrap: anywhere;
}
tr > th:first-child,
.muted {
  font-size: 13px;
  color: var(--quiet);
}
tr > th:first-child {
  padding-inline: 2px;
}
th > svg,
.original th svg {
  width: 16px;
  height: 16px;
  margin-right: 8px;
  vertical-align: -3px;
}
.live {
  background: color-mix(in srgb, var(--warm) 82%, var(--paper));
}
.chosen {
  border-top: 2px solid var(--signal);
}
.shelf,
.pick {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  min-height: 58px;
  text-align: left;
}
.shelf svg {
  color: var(--signal);
}
strong,
small {
  display: block;
}
strong {
  font-size: 15px;
}
small {
  margin-top: 4px;
  font-weight: 400;
}
td .grade {
  justify-content: flex-start;
  padding: 0;
  min-height: 34px;
}
.track {
  display: inline-block;
  vertical-align: middle;
  width: 38%;
  margin-left: 12px;
  height: 4px;
  background: var(--line);
  border-radius: 8px;
  overflow: hidden;
}
.track i {
  display: block;
  height: 100%;
  background: var(--quiet);
}
.original > :is(th, td) {
  height: 0;
  padding-block: 0;
  border: 0;
}
.original td {
  font: 12.5px/1.7 var(--mono);
}
.original .release-text {
  padding-block: 12px;
}
.summary {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--quiet);
  padding: 17px 0;
}
.selected {
  text-align: right;
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.version {
  display: flex;
  justify-content: flex-end;
  margin: 0 0 14px;
}
.version label {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: 10px;
  white-space: nowrap;
  font-size: 13px;
}
.version select {
  color: inherit;
  font: inherit;
  min-width: 0;
  max-width: 60vw;
  background: var(--wash);
  border: 0;
  border-radius: 8px;
  padding: 9px;
}
.pair {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin: 2px 0 14px;
}
.pair button {
  border-radius: 11px;
  min-height: 44px;
  padding: 6px;
  background: var(--wash);
  overflow-wrap: anywhere;
}
.pair button[aria-pressed='true'] {
  background: var(--warm);
  color: var(--signal);
}
@media (max-width: 800px) {
  .rc-toolbar {
    padding-block: 0 4px;
  }
  .pair {
    margin: 0 0 10px;
  }
  .shelf,
  .pick {
    min-height: 46px;
  }
  .legend {
    width: 22%;
  }
  th,
  td {
    padding: 5px 10px;
    font-size: 13px;
    height: 35px;
  }
  strong {
    font-size: 14px;
  }
  small {
    font-size: 12px;
  }
  .track,
  .shelf svg {
    display: none;
  }
}
@media (max-width: 530px) {
  .legend {
    width: 61px;
  }
  th > svg,
  .original th svg {
    display: none;
  }
  tr > th:first-child,
  .muted,
  th,
  td {
    font-size: 12.5px;
  }
  th,
  td {
    padding-inline: 6px;
  }
  .original td {
    font-size: 11.5px;
  }
}
@media (max-width: 365px) {
  .legend {
    width: 54px;
  }
  .rc-actions button svg:first-child,
  .rc-toolbar > div > button:last-child svg {
    display: none;
  }
}
</style>
