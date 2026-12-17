<script setup lang="ts">
import { ref, watch } from 'vue'
import { ChevronDown, ChevronRight } from '@lucide/vue'
import InlineReveal from './InlineReveal.vue'

const props = defineProps<{ mobile: boolean; title: string }>()
const emit = defineEmits<{ toggle: [show: boolean] }>()
const open = ref(false)
watch(open, (show) => emit('toggle', show))
function toggle(event: Event) {
  if (!props.mobile) open.value = (event.target as HTMLDetailsElement).open
}
</script>
<template>
  <component :is="mobile ? 'section' : 'details'" class="settings-section" :open="open" @toggle.self="toggle">
    <button
      v-if="mobile"
      type="button"
      class="section-trigger inline-toggle"
      :aria-expanded="open"
      @click="open = !open"
    >
      {{ title }}<ChevronDown />
    </button>
    <summary v-else class="spec">{{ title }}<ChevronRight /></summary>
    <InlineReveal v-if="mobile" :open="open"><slot /></InlineReveal>
    <slot v-else />
  </component>
</template>
<style scoped>
.settings-section {
  border-bottom: 1px solid var(--line);
}
summary {
  cursor: pointer;
  list-style: none;
}
summary::-webkit-details-marker {
  display: none;
}
details[open] > summary svg {
  transform: rotate(90deg);
}
.section-trigger {
  width: 100%;
  justify-content: space-between;
  min-height: 62px;
  font-weight: 550;
  font-size: 16px;
}
.section-trigger[aria-expanded='true'] svg {
  color: var(--signal);
}
</style>
