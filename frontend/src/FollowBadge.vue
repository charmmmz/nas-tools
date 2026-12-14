<script setup lang="ts">
import { CircleCheck, CircleDashed, CircleHelp, Clock3 } from '@lucide/vue'
import { progress } from './api'
import { taskLabel } from './filmStatus'
import type { Episode } from './following'
import DownloadRing from './DownloadRing.vue'
defineProps<{ ep: Episode; compact?: boolean }>()
const colors = { have: 'ok', miss: 'hot', job: 'ice', later: 'muted', unknown: 'muted' }
const text = { have: '已入库', miss: '待补', job: '下载中', later: '未播', unknown: '待核对' }
</script>
<template>
  <span class="f-line trail" :class="colors[ep.state]" :title="ep.task ? taskLabel(ep.task) : text[ep.state]">
    <CircleCheck v-if="ep.state === 'have'" /><CircleDashed v-else-if="ep.state === 'miss'" /><Clock3
      v-else-if="ep.state === 'later'"
    />
    <DownloadRing v-else-if="ep.task" :task="ep.task" /><CircleHelp v-else />
    <template v-if="!compact">{{
      ep.state === 'job' && ep.task
        ? ep.task.state === 'Stoped'
          ? '已暂停'
          : ep.task.state === 'Queued'
            ? '排队中'
            : ep.task.noprogress
              ? '下载中'
              : progress(ep.task.progress) + '%'
        : text[ep.state]
    }}</template>
  </span>
</template>
