<script setup lang="ts">
import { ArrowLeftRight, ChevronDown, ChevronRight, CircleCheck, Info, TvMinimal } from '@lucide/vue'
import { weights, scoreFields, unknown, type Candidate, type Preferences } from './resourceScore'
import type { Shelf } from './resourceData'
import ResourceModal from './ResourceModal.vue'
import ResourceField from './ResourceField.vue'
const props = defineProps<{
  item: Candidate
  other?: Candidate
  shelf: Shelf
  weight: Preferences['weight']
  device: string
  busy: boolean
  error: string
}>()
const emit = defineEmits<{
  close: []
  profile: []
  switch: [id: number]
  weight: [n: Preferences['weight']]
  retry: []
}>()
function change(event: Event) {
  const select = event.target as HTMLSelectElement
  const next = weights.find((w) => w === Number(select.value))
  // Keep the persisted value visible if saving fails.
  select.value = String(props.weight)
  if (next) emit('weight', next)
}
</script>
<template>
  <ResourceModal title="推荐分" class="breakdown" @close="emit('close')">
    <template #action>
      <label class="weight"
        >做种权重 <b>{{ weight }}%</b><ChevronDown />
        <select :value="weight" aria-label="做种权重" :disabled="busy" @change="change">
          <option v-for="w in weights" :value="w" :key="w">做种 {{ w }}% · 片源 {{ 25 - w }}%</option>
        </select>
      </label>
    </template>
    <div class="scorehead" aria-live="polite">
      <b>{{ item.grade }}</b>
      <div>
        <strong>{{ item.title }}</strong><small
          >{{ item.specs.site }} · {{ item.specs.size }} · 影音优先</small
        >
      </div>
      <button v-if="other" :aria-label="'对照 ' + other.title" @click="emit('switch', other.id)">
        <ArrowLeftRight /><span>{{ other.short }}</span>
      </button>
    </div>
    <div v-if="shelf.status || shelf.versions.length > 1" class="context">
      {{ shelf.status || '库内文件 · ' + (shelf.file || '版本 1') }}
      <button v-if="shelf.failed" @click="emit('retry')">重试</button>
    </div>
    <table aria-label="与库内版本对照">
      <colgroup>
        <col class="label" />
        <col class="local" />
        <col />
        <col class="score" />
      </colgroup>
      <thead>
        <tr>
          <th>项目</th>
          <th><CircleCheck v-if="shelf.specs" />库内版本</th>
          <th>候选版本</th>
          <th>得分</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="k in scoreFields" :key="k">
          <th scope="row"><ResourceField :field="k" /></th>
          <td>{{ shelf.specs?.[k] || '—' }}</td>
          <td :class="{ muted: item.specs[k] === unknown }">
            {{ item.specs[k] }}{{ k === 'seeds' && item.seeds !== null ? ' 人' : '' }}
          </td>
          <td>
            <span v-if="k === 'subs' || k === 'size'" aria-label="不计分" class="muted">—</span>
            <template v-else
              >{{ item.points[k] ?? '—' }}<small> / {{ item.limits[k] }}</small></template
            >
          </td>
        </tr>
      </tbody>
    </table>
    <div class="notes"><span>做种达到 50 人得满分</span><span>字幕和大小不计分</span></div>
    <p v-if="item.missing">
      {{
        item.missing === 100 ? '暂无可计分的资料。' : '仅显示已确认得分，另有 ' + item.missing + ' 分待确认。'
      }}
    </p>
    <p v-if="error" class="accent" role="alert">{{ error }}</p>
    <button class="player" :disabled="busy" @click="emit('profile')">
      <Info v-if="item.issues.length" class="accent" /><TvMinimal v-else />{{ device }}<ChevronRight />
    </button>
    <p v-if="item.issues.length">{{ item.issues.join('、') }} 的播放方式待确认，保留原分。</p>
  </ResourceModal>
</template>
<style scoped>
.breakdown {
  width: min(612px, calc(100% - 16px));
  font-variant-numeric: tabular-nums;
}
.weight,
.player {
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--wash);
  border-radius: 10px;
  font-size: 13px;
}
.weight {
  position: relative;
  min-height: 38px;
  padding: 0 12px;
  color: var(--quiet);
}
.weight b {
  color: var(--ink);
}
.weight select {
  position: absolute;
  inset: 0;
  width: 100%;
  opacity: 0;
  cursor: pointer;
}
.weight:focus-within {
  outline: 2px solid var(--signal);
}
.weight svg {
  width: 14px;
}
.scorehead {
  display: flex;
  align-items: center;
  gap: 16px;
  margin: 4px 0 19px;
  overflow-wrap: anywhere;
}
.scorehead > b {
  font: 700 48px/1 Arial;
  letter-spacing: -0.065em;
  color: var(--signal);
}
.scorehead > div {
  flex: 1;
}
.scorehead strong {
  display: block;
  font-size: 17px;
  line-height: 1.32;
  margin-bottom: 3px;
}
.scorehead button {
  max-width: 30%;
  font-size: 13px;
  min-height: 42px;
}
.scorehead button span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.context,
p,
.notes {
  font-size: 13px;
  color: var(--quiet);
  overflow-wrap: anywhere;
}
.context {
  margin: 0 0 8px;
}
.context button {
  margin-left: 8px;
  color: var(--signal);
}
table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  text-align: left;
  line-height: 1.36;
}
.label {
  width: 21%;
}
.local {
  width: 30%;
}
.score {
  width: 15%;
}
th,
td {
  height: 46px;
  border-block: 1px solid var(--line);
  padding: 8px 8px 8px 0;
  overflow-wrap: anywhere;
}
th,
td:nth-child(2),
.muted {
  color: var(--quiet);
  font-weight: 450;
}
th {
  font-size: 13px;
}
thead th {
  height: 39px;
  font-weight: 550;
}
th svg {
  width: 15px;
  height: 15px;
  vertical-align: -3px;
  margin-right: 5px;
}
:is(td, th):nth-child(3) {
  background: color-mix(in srgb, var(--warm) 78%, var(--panel));
  padding-left: 14px;
  font-weight: 550;
}
thead th:nth-child(3) {
  border-top: 2px solid var(--signal);
  color: var(--signal);
}
:is(td, th):last-child {
  text-align: right;
  padding-right: 0;
  font-weight: 600;
  white-space: nowrap;
}
td small {
  font-size: 0.88em;
  font-weight: 400;
}
.notes {
  display: flex;
  justify-content: space-between;
  gap: 5px;
  margin: 13px 0;
}
.player {
  width: 100%;
  padding: 0 13px;
  min-height: 46px;
  font-size: 14px;
  margin-top: 13px;
}
.player svg:last-child {
  margin-left: auto;
}
p {
  margin-top: 9px;
}
@media (max-width: 550px) {
  .scorehead {
    gap: 10px;
    margin-bottom: 14px;
  }
  .scorehead > b {
    font-size: 38px;
  }
  .scorehead strong {
    font-size: 14px;
  }
  .scorehead small,
  .weight,
  .notes,
  p,
  .context {
    font-size: 12px;
  }
  .weight {
    min-height: 40px;
    padding-inline: 8px;
    gap: 5px;
  }
  th,
  td {
    font-size: 12.5px;
    padding-right: 4px;
    height: 43px;
  }
  .label {
    width: 62px;
  }
  .score {
    width: 49px;
  }
  .local {
    width: 30%;
  }
  :is(td, th):nth-child(3) {
    padding-left: 7px;
  }
  th svg {
    display: none;
  }
}
@media (max-width: 380px) {
  .scorehead button span {
    display: none;
  }
  .scorehead button {
    width: 36px;
  }
  .scorehead strong {
    font-size: 13px;
  }
  .notes {
    flex-wrap: wrap;
  }
}
</style>
