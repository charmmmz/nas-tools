<script setup lang="ts">
import { computed } from 'vue'
import { type Activity, timelineSteps } from './activity'
import { type Download, progress } from './api'
import DownloadRing from './DownloadRing.vue'

const props = defineProps<{ events: Activity['events']; live?: Download }>()
const steps = computed(() => timelineSteps(props.events, props.live))
</script>

<template>
  <ol class="event-track" aria-label="任务时间轴">
    <li v-for="(step, i) in steps" :key="steps.length - i" :aria-current="i === 0 ? 'step' : undefined">
      <span class="event-node" :class="i === 0 ? step.tone : ''">
        <DownloadRing v-if="step.running" :task="step.running" />
        <component v-else :is="step.icon" aria-hidden="true" />
      </span>
      <span class="event-copy">
        <strong>{{ step.title }}</strong>
        <small v-if="step.detail || step.running">
          {{ step.detail
          }}<span v-if="step.running" class="live-value"
            >{{ step.detail ? ' · ' : '' }}{{ progress(step.running.progress) }}%</span
          >
        </small>
      </span>
      <time :datetime="step.date.toISOString()" :title="step.date.toLocaleString('zh-CN')">
        <span v-if="step.dateLabel">{{ step.dateLabel }}</span
        >{{ step.time }}
      </time>
    </li>
  </ol>
</template>

<style scoped>
.event-track {
  margin: 12px 0 0;
  padding: 0;
  list-style: none;
  --ring-size: 18px;
  --ring-color: var(--signal);
  container-type: inline-size;
}
.event-track li {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: start;
  position: relative;
  padding: 9px 0 14px;
  line-height: 22px;
  min-height: 52px;
  color: var(--muted, color-mix(in srgb, var(--ink) 78%, var(--paper)));
  font-size: 14px;
}
.event-track li:not(:last-child)::before {
  content: '';
  position: absolute;
  left: 10.5px;
  top: 34px;
  bottom: -6px;
  border-left: 1px solid var(--line);
}
.event-track li:first-child {
  color: var(--ink);
}
.event-node {
  display: grid;
  place-items: center;
  height: 22px;
  color: var(--quiet);
}
.event-node svg {
  width: 17px;
  height: 17px;
}
.live-value,
.event-node.blue,
.event-node.saved {
  color: var(--signal);
}
.event-node.green {
  color: var(--green, light-dark(#257451, #8fcea7));
}
.event-node.issue {
  color: var(--issue, light-dark(#ad3731, #ff8d83));
}
.event-copy {
  overflow-wrap: anywhere;
}
.event-copy strong {
  font-weight: 500;
}
li:first-child strong {
  font-weight: 600;
}
.event-copy small,
.event-track time {
  font-size: 12px;
  color: var(--quiet);
}
.event-copy small {
  display: block;
  margin-top: 2px;
  line-height: 18px;
}
.event-track time {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
time span {
  margin-right: 8px;
}
@container (max-width: 425px) {
  .event-track li {
    gap: 9px;
  }
  time span {
    display: block;
    margin: 0;
  }
}
</style>
