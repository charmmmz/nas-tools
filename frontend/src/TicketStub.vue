<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ seat: number; vertical?: boolean }>()
// Print the same decorative pattern on both sides of a seat.
const bars = computed(() => {
  let seed = props.seat
  let path = ''
  for (let x = 0; x < 100;) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
    const width = (1 + ((seed >>> 11) % 4)) * 0.6
    path += 'M' + x.toFixed(1) + ' 0h' + width + 'v1H' + x.toFixed(1) + 'Z'
    x += width + ((seed >>> 5) % 3 === 0 ? 1.7 : 0.9)
  }
  return path
})
</script>

<template>
  <span class="stub" :class="{ vertical }" aria-hidden="true">
    <span class="numbers">
      <span>ROW<b>09</b></span>
      <span>SEAT<b>{{ String(seat).padStart(2, '0') }}</b></span>
    </span>
    <svg viewBox="0 0 100 1" preserveAspectRatio="none"><path :d="bars" fill="currentColor" /></svg>
  </span>
</template>

<style scoped>
.stub {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 100%;
}
.numbers { display: flex; gap: 11cqw; font: 600 max(9px, 9cqw)/1.2 var(--mono); letter-spacing: .55px; text-align: center }
b { display: block; font: bold 21.4cqw/1 var(--latin); font-variant-numeric: tabular-nums }
.numbers span:last-child b { color: #a64224 }
svg { width: 79%; height: 10.2cqw; margin-top: 7.5cqw }
.vertical .numbers { flex-direction: column; gap: 28cqw; font-size: max(9px, 12.5cqw) }
.vertical b { font-size: 37cqw }
.vertical svg { width: 70%; height: 27cqw; margin-top: 32cqw }
</style>
