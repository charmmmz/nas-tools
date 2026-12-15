<script setup lang="ts">
import { ArrowDown, ArrowUp, ChevronRight, CircleAlert, Pause, Play } from '@lucide/vue'
import { bytes, description, eta, jobTitle, speed, useQueue, type Job } from './queue'
import { progress } from './api'
import Poster from './Poster.vue'
defineProps<{ item: Job; selected?: boolean }>()
defineEmits<{ pick: [] }>()
const {
  busy,
  control,
  query: { error },
} = useQueue()
</script>
<template>
  <article class="dq-row" :class="{ current: selected }">
    <button class="dq-pick" :aria-pressed="!!selected" @click="$emit('pick')">
      <Poster :src="item.image" />
      <span class="dq-info">
        <span class="dq-title"
          ><strong :title="item.name">{{ jobTitle(item) }}</strong
          ><small>{{ item.episode || item.year }}</small></span
        >
        <small v-if="item.date">{{ item.date }} · {{ item.site || '下载记录' }}</small>
        <small v-else-if="error">上次进度 {{ progress(item.progress) }}%</small>
        <small v-else-if="item.state === 'Downloading'"
          ><b><ArrowDown />{{ item.download_speed || speed(item.down) }}</b
          >{{ item.eta_text || eta(item.eta) }}</small
        >
        <small v-else-if="item.state === 'Seeding'"
          ><b class="dq-up"><ArrowUp />{{ speed(item.up) }}</b
          >分享率 {{ item.ratio }}</small
        >
        <small v-else
          ><CircleAlert v-if="item.issue || item.state === 'Error'" />{{ description(item) }} ·
          {{ bytes(item.size) }}</small
        >
      </span>
      <small v-if="!error && !item.complete && !item.date && !item.noprogress">{{ progress(item.progress) }}%</small>
      <CircleAlert class="dq-issue" v-if="item.issue" />
    </button>
    <button
      v-if="!item.nomenu && !item.date && !['Error', 'Checking', 'Queued'].includes(item.state)"
      class="dq-toggle"
      :aria-label="
        (item.state === 'Stoped' ? '继续' : '暂停') +
        (item.complete ? '做种' : '下载') +
        ' · ' +
        jobTitle(item)
      "
      :disabled="busy.has(item.id) || !!error"
      @click="control(item)"
    >
      <span
        :class="{ 'dq-ring': !item.complete, paused: item.state === 'Stoped' }"
        :style="{ '--done': progress(item.progress) + '%' }"
      >
        <Play v-if="item.state === 'Stoped'" /><Pause v-else />
      </span>
    </button>
    <ChevronRight v-else aria-hidden="true" class="dq-right" />
  </article>
</template>
