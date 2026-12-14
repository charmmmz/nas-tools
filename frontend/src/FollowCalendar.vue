<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { ChevronLeft, ChevronRight, ChevronDown, ChevronUp } from '@lucide/vue'
import { calendarDays, dayName, moveDay, shortDay } from './following'
const props = defineProps<{ day: string; today: string; counts: Map<string, number> }>()
const emit = defineEmits<{ select: [day: string] }>()
const month = ref(false)
const grid = ref<HTMLElement>()
const days = computed(() => calendarDays(props.day, month.value))
function choose(d: string) {
  emit('select', d)
  month.value = false
}
function keys(event: KeyboardEvent) {
  const by: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }
  if (!by[event.key]) return
  event.preventDefault()
  emit(
    'select',
    moveDay((event.target as HTMLElement).closest('button')?.dataset.date || props.day, by[event.key]),
  )
  nextTick(() => grid.value?.querySelector<HTMLButtonElement>('[aria-pressed=true]')?.focus())
}
</script>
<template>
  <div class="f-line calhead">
    <button
      class="year"
      :aria-label="month ? '收起月历' : '展开播出月历'"
      :aria-expanded="month"
      @click="month = !month"
    >
      {{ day.slice(0, 4) }} 年 {{ Number(day.slice(5, 7)) }} 月<ChevronUp v-if="month" /><ChevronDown
        v-else
      />
    </button>
    <span class="grow"></span>
    <button
      class="ico"
      :aria-label="month ? '上个月' : '上一周'"
      @click="emit('select', moveDay(day, month ? -1 : -7, month))"
    >
      <ChevronLeft />
    </button>
    <button class="now" @click="choose(today)">今天</button>
    <button
      class="ico"
      :aria-label="month ? '下个月' : '下一周'"
      @click="emit('select', moveDay(day, month ? 1 : 7, month))"
    >
      <ChevronRight />
    </button>
  </div>
  <div
    ref="grid"
    class="days"
    :class="{ month }"
    role="group"
    aria-label="播出日期"
    @keydown="keys"
    @keydown.esc.stop="month = false"
  >
    <template v-if="month"
      ><span class="dow" v-for="c in '一二三四五六日'" :key="c">{{ c }}</span></template
    >
    <button
      v-for="d in days"
      :key="d"
      :data-date="d"
      :tabindex="day === d ? 0 : -1"
      class="day"
      :class="{ today: d === today, other: d.slice(0, 7) !== day.slice(0, 7) }"
      :aria-pressed="d === day"
      :aria-label="shortDay(d) + ' 星期' + dayName(d) + '，' + (counts.get(d) || 0) + ' 条日程'"
      @click="choose(d)"
    >
      <span v-if="!month">{{ dayName(d) }}</span
      ><strong>{{ Number(d.slice(8)) }}</strong
      ><span class="f-dots"><i v-for="i in Math.min(counts.get(d) || 0, 3)" :key="i"></i></span>
    </button>
  </div>
</template>
