<script setup lang="ts">
import { RefreshCw } from '@lucide/vue'
import LoadingStatus from './LoadingStatus.vue'
defineProps<{ busy?: boolean; loadingLabel?: string; error?: Error | null; empty?: string }>()
defineEmits<{ retry: [] }>()
</script>
<template>
  <div v-if="busy" class="notice">
    <LoadingStatus :label="loadingLabel || '正在加载'" />
  </div>
  <div v-else class="notice" role="status">
    {{ error?.message || empty || '暂无内容' }}
    <button class="link" @click="$emit('retry')"><RefreshCw />刷新</button>
  </div>
</template>
