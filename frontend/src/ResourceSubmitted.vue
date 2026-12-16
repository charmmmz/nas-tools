<script setup lang="ts">
import { onUnmounted, ref, watch } from 'vue'
import { useQueryClient } from '@tanstack/vue-query'
import { ArrowRight } from '@lucide/vue'

const props = defineProps<{ id: string; inline?: boolean }>()
const cache = useQueryClient()
const visible = ref(false)
let timer: number
watch(() => props.id, (id) => {
  clearTimeout(timer)
  visible.value = !!id
  if (!id) return
  void cache.invalidateQueries({ queryKey: ['search-tasks'] })
  if (!props.inline) timer = window.setTimeout(() => (visible.value = false), 6500)
}, { immediate: true })
onUnmounted(() => clearTimeout(timer))
</script>

<template>
  <div v-if="visible" :class="inline ? 'submitted' : 'toast'" role="status">
    已提交后台搜索
    <RouterLink class="link" :to="'/resources/' + id">查看结果 <ArrowRight /></RouterLink>
  </div>
</template>

<style scoped>
.submitted {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-height: 48px;
  color: var(--quiet);
  font-size: 14px;
  border-bottom: 1px solid var(--line);
}
.submitted a {
  color: var(--signal);
  min-height: 44px;
}
.toast {
  width: max-content;
}
.toast a {
  pointer-events: auto;
  color: inherit;
  text-decoration: underline;
  text-underline-offset: 3px;
}
</style>
