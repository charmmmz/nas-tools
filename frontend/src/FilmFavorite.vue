<script setup lang="ts">
import { computed, watch } from 'vue'
import { Heart, RefreshCw } from '@lucide/vue'
import type { Film } from './api'
import { appearance } from './appearance'
import { bookmarkKey } from './discoverModel'
import { useDiscoverySettings } from './discoverySettings'

const props = defineProps<{ film: Film }>()
const { settings, busy, message, saved, toggle, retry, refreshing, error } = useDiscoverySettings()
watch(() => props.film.key, () => retry({ cancelRefetch: false }), { immediate: true })
const saveable = computed(() =>
  /^(?:local:[\w-]{1,100}|(?:MOV|TV):(?:BG:|DB:)?\d{1,16})$/.test(bookmarkKey(props.film)),
)
const favorite = computed(() => saved(props.film))
const unavailable = computed(() => settings.value?.favorites_error || error.value?.message)
const label = computed(() => unavailable.value ? '重新读取收藏' : favorite.value ? '取消收藏' : '收藏')

async function activate(event: MouseEvent) {
  if (unavailable.value) {
    message.value = ''
    await retry()
    return
  }
  const button = event.currentTarget as HTMLButtonElement
  const wasSaved = favorite.value
  const changed = await toggle(props.film)
  if (changed !== true || unavailable.value || wasSaved === favorite.value || !button.isConnected) return
  if (appearance.reduce || matchMedia('(prefers-reduced-motion: reduce)').matches) return
  button.querySelector('svg')?.animate(
    [{ transform: 'scale(.9)' }, { transform: 'scale(1.16)' }, { transform: 'scale(1)' }],
    { duration: 210, easing: 'ease-in-out' },
  )
}
</script>

<template>
  <button v-if="saveable" type="button" class="fd-favorite"
    :aria-label="label" :title="label" :aria-pressed="unavailable ? undefined : favorite"
    :disabled="busy || refreshing" @click="activate">
    <span aria-hidden="true">
      <RefreshCw v-if="unavailable" />
      <Heart v-else :fill="favorite ? 'currentColor' : 'none'" />
    </span>
    {{ unavailable ? '重试' : favorite ? '已收藏' : '收藏' }}
  </button>
  <span v-if="message || unavailable" class="fd-warning" role="alert">{{ message || unavailable }}</span>
</template>
