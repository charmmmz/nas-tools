<script setup lang="ts">
import { RefreshCw } from '@lucide/vue'
defineProps<{ busy?: boolean; error?: Error | null; empty?: string }>()
defineEmits<{ retry: [] }>()
</script>
<template>
  <div class="notice" role="status">
    <span v-if="busy" class="loading"></span>
    {{ busy ? '正在加载…' : error?.message || empty || '暂无内容' }}
    <button v-if="!busy" class="link" @click="$emit('retry')"><RefreshCw />刷新</button>
  </div>
</template>
