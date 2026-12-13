<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Film as FilmIcon } from '@lucide/vue'
import { imageUrl } from './api'
const props = defineProps<{ src?: string }>()
const url = computed(() => imageUrl(props.src))
const failed = ref(false)
watch(url, () => (failed.value = false))
</script>
<template>
  <img v-if="url && !failed" :key="url" alt="" :src="url" loading="lazy" @error="failed = true" />
  <span v-else class="placeholder" aria-hidden="true"><FilmIcon /></span>
</template>
