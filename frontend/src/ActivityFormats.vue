<script setup lang="ts">
import { computed } from 'vue'
import type { Activity } from './activity'
import { activityFormats } from './library'
import FilmListFormats from './FilmListFormats.vue'

const props = defineProps<{ item: Activity }>()
const formats = computed(() => activityFormats(props.item))
</script>

<template>
  <FilmListFormats v-if="formats" :formats="formats" />
</template>
