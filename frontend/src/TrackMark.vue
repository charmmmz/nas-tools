<script setup lang="ts">
import { computed } from 'vue'
import { trackStyle } from './formatMetrics'
import { markURL } from './providerMarks'

const props = defineProps<{ codec: string }>()
const codecIcons = import.meta.glob<string>('./assets/formats/tracks/*.svg', {
  eager: true,
  import: 'default',
  query: '?url',
})
const codecId = computed(() => props.codec.toLowerCase())
const codecIcon = computed(() => {
  const style = trackStyle(codecId.value)
  const asset = codecIcons[`./assets/formats/tracks/${codecId.value}.svg`]
  return style && asset ? { ...style, '--mask': markURL(asset) } : undefined
})
</script>
<template>
  <span v-if="codecIcon" class="lib-codec-icon" :class="'fmt-' + codecId"
    role="img" :aria-label="codec" :style="codecIcon" />
  <span v-else class="lib-plain-codec">{{ codec }}</span>
</template>
<style scoped>
.lib-codec-icon {
  display: block;
  background-color: var(--mark-ink);
  -webkit-mask: var(--mask) center / contain no-repeat;
  mask: var(--mask) center / contain no-repeat;
}
.lib-plain-codec {
  overflow-wrap: anywhere;
  font-size: .92em;
}
</style>
