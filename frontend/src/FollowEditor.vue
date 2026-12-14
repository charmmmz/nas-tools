<script setup lang="ts">
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { BookmarkPlus, Check, ChevronDown } from '@lucide/vue'
import { classic, request } from './api'
import { labels, seasonLabel, type Rules, type Sub, type Work } from './following'
const props = defineProps<{ work: Work; sub?: Sub; busy: boolean; seasons: number[]; adding: boolean }>()
const emit = defineEmits<{ back: []; save: [rules: Rules]; season: [n: number] }>()
// A background refresh must never change the revision associated with this draft.
const original = props.sub
const fields = { source: '片源', rss: '订阅站点', search: '搜索站点' }
const rules = ref<Rules>(
  original?.rules
    ? JSON.parse(JSON.stringify(original.rules))
    : { quality: '', source: [], rss: [], search: [], word: '' },
)
type Options = Record<keyof typeof fields | 'quality', string[]>
const { data, error, refetch } = useQuery({
  queryKey: ['following-options'],
  queryFn: ({ signal }) => request<Options>('following/options', signal),
  enabled: original?.rules !== null,
  staleTime: 60000,
})
const unavailable = computed(
  () =>
    data.value &&
    (Object.keys(fields) as (keyof typeof fields)[]).some((k) =>
      rules.value[k].some((v) => !data.value![k].includes(v)),
    ),
)
</script>
<template>
  <label v-if="adding && work.type === 'TV'" class="rowline"
    ><span>订阅季</span>
    <select
      aria-label="订阅季"
      :value="work.season"
      :disabled="busy"
      @change="emit('season', Number(($event.target as HTMLSelectElement).value))"
    >
      <option v-for="n in seasons" :key="n" :value="n">第 {{ n }} 季</option>
    </select></label
  >
  <template v-if="original?.rules === null">
    <p>这条订阅使用原版条件。请在原版编辑，以保留现有规则。</p>
    <a class="list-link" :href="classic(work.type === 'TV' ? 'tv_rss' : 'movie_rss')">前往原版订阅</a>
  </template>
  <template v-else-if="data">
    <div class="rules">
      <label class="rowline"
        ><span>分辨率</span
        ><select v-model="rules.quality" :disabled="busy">
          <option value="">不限</option>
          <option v-for="q of data.quality" :value="q" :key="q">{{ labels[q] || q }}</option>
        </select></label
      >
      <details v-for="(label, k) of fields" :key="k">
        <summary class="rowline">
          <span>{{ label }}</span
          ><span>{{ rules[k].map((v) => labels[v] || v).join('、') || '不限' }} <ChevronDown /></span>
        </summary>
        <div class="choice-group">
          <label v-for="v of new Set([...data[k], ...rules[k]])" :key="v" class="f-line">
            <input type="checkbox" v-model="rules[k]" :value="v" :disabled="busy" />{{ labels[v] || v
            }}{{ !data[k].includes(v) ? '（不可用）' : '' }}</label
          >
          <small v-if="!data[k].length">暂无可选{{ label }}</small>
        </div>
      </details>
      <label class="rowline"
        ><span>包含关键词</span
        ><input v-model.trim="rules.word" placeholder="不限" maxlength="40" :disabled="busy"
      /></label>
    </div>
    <p class="footnote">
      {{ work.type === 'TV' ? '只对' + seasonLabel(work) + '生效。' : '' }}共享订阅，更改对所有用户生效。{{
        original ? '已有文件和下载任务不受影响。' : '命中后会按下载规则处理。'
      }}
    </p>
    <p v-if="unavailable" class="danger">部分站点已不可用，请重新选择。</p>
    <div class="tail">
      <button class="f-soft" :disabled="busy" @click="emit('back')">返回</button>
      <button
        class="f-primary"
        :disabled="busy || unavailable || (work.type === 'TV' && !work.season)"
        @click="emit('save', rules)"
      >
        <Check v-if="original" /><BookmarkPlus v-else />{{
          busy
            ? '正在保存…'
            : original
              ? '保存条件'
              : work.season
                ? '订阅第 ' + work.season + ' 季'
                : '确认订阅'
        }}
      </button>
    </div>
  </template>
  <button class="f-soft" v-else-if="error" @click="refetch()">加载条件失败，重试</button>
  <p class="blank" v-else>正在读取可用条件…</p>
</template>
