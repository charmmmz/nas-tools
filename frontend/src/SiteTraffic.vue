<script setup lang="ts">
import { computed, ref } from 'vue'
import { bytes } from './queue'
import type { Entry } from './management'
const props = defineProps<{ row: Entry }>()
const days = ref(7)
const points = computed(() => props.row.series?.slice(0, days.value).reverse() || [])
const maximum = computed(() => Math.max(1, ...points.value.flatMap((p) => [p.up || 0, p.down || 0])))
const axes = { up: '↑ 上传', down: '↓ 下载' }
function total(axis: keyof typeof axes) {
  const values = points.value.flatMap((p) => (p[axis] === null ? [] : [p[axis]]))
  return { count: values.length, sum: values.length ? bytes(values.reduce((a, b) => a + b, 0)) : '—' }
}
</script>
<template>
  <section class="traffic">
    <div class="tabs" aria-label="统计时段">
      <button type="button" v-for="n in [1, 7, 30]" :key="n" :aria-pressed="days === n" @click="days = n">
        {{ n === 1 ? '今日' : '近 ' + n + ' 天' }}
      </button>
    </div>
    <div class="totals">
      <div v-for="(label, axis) in axes" :key="axis" :class="axis">
        <small>{{ label }} · {{ total(axis).count }} / {{ days }} 天</small
        ><strong>{{ total(axis).sum }}</strong>
      </div>
    </div>
    <small>按相邻两天的累计差值计算。缺少记录或计数回退时留空，不计入合计。</small>
    <div class="chart" tabindex="0" aria-label="每日上传和下载明细">
      <div v-for="point in points" :key="point.date" class="date">
        <time :datetime="point.date">{{ point.date.slice(5).replace('-', '/') }}</time>
        <div class="bars">
          <div v-for="(label, axis) in axes" :key="axis" :class="['axis', axis]">
            <span class="traffic-bar" aria-hidden="true"
              ><i :style="{ width: ((point[axis] || 0) / maximum) * 100 + '%' }"></i
            ></span>
            <span :aria-label="label + ' ' + (point[axis] == null ? '无数据' : bytes(point[axis]))"
              >{{ label[0] }} {{ bytes(point[axis] ?? undefined) }}</span
            >
          </div>
        </div>
      </div>
    </div>
    <small v-if="days === 1">只记录每日快照。{{ row.detail ? '最近更新 ' + row.detail : '' }}</small>
  </section>
</template>
<style scoped>
.traffic {
  width: min(470px, 100%);
  min-width: min(400px, 100%);
  font-variant-numeric: tabular-nums;
}
.totals,
.date,
.axis {
  display: grid;
  gap: 14px;
  align-items: center;
}
.totals {
  grid-template-columns: 1fr 1fr;
  margin: 19px 0 12px;
}
strong {
  font-size: clamp(20px, 4vw, 28px);
  letter-spacing: -0.03em;
}
.chart {
  max-height: min(385px, 52dvh);
  overflow: auto;
  margin: 14px 0;
}
.date {
  grid-template-columns: 44px 1fr;
  border-top: 1px solid var(--line);
  padding: 6px 0;
  font-size: 12px;
}
time {
  color: var(--quiet);
}
.axis {
  grid-template-columns: minmax(64px, 1fr) 82px;
  text-align: right;
  line-height: 1.6;
}
.traffic-bar {
  display: block;
  height: 7px;
  border-radius: 5px;
  background: var(--wash);
  overflow: hidden;
}
.traffic-bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: currentColor;
}
.up {
  color: light-dark(#29679c, #77bdff);
}
.down {
  color: var(--signal);
}
@media (max-width: 540px) {
  .traffic {
    width: 100%;
    min-width: 0;
  }
  .axis,
  .date {
    gap: 6px;
  }
}
</style>
