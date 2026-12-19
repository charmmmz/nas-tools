<script setup lang="ts">
import { ChevronDown, type LucideIcon } from '@lucide/vue'
import InlineReveal from './InlineReveal.vue'

defineProps<{ title: string; icon: LucideIcon; note?: string }>()
const open = defineModel<boolean>({ default: false })
</script>

<template>
  <div class="queue-section">
    <button class="inline-toggle" :aria-expanded="open" @click="open = !open">
      <component :is="icon" aria-hidden="true" />
      {{ title }}
      <small>{{ note }}</small>
      <ChevronDown aria-hidden="true" />
    </button>
    <InlineReveal :open="open"><slot /></InlineReveal>
  </div>
</template>

<style scoped>
.queue-section {
  border-top: 1px solid var(--line);
}
.inline-toggle {
  display: flex;
  align-items: center;
  width: 100%;
  min-height: 54px;
  gap: 11px;
  font-weight: 550;
}
.inline-toggle small {
  margin-left: auto;
  font-weight: 400;
}
.inline-toggle svg {
  color: var(--quiet);
  width: 18px;
}
.inline-toggle svg:last-child {
  width: 15px;
}
.inline-toggle:is(:hover, [aria-expanded='true']),
.inline-toggle:is(:hover, [aria-expanded='true']) svg {
  color: var(--signal);
}
</style>
