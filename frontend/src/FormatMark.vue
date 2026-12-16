<script setup lang="ts">
import { formatStyle } from './formatMetrics'
import { markURL } from './providerMarks'
import { formats, type Mark } from './library'

defineProps<{ name: Mark; compact?: boolean }>()
const icons = import.meta.glob<string>('./assets/formats/*.svg', {
  eager: true,
  import: 'default',
  query: '?url',
})
</script>
<template>
  <span class="format-mark" :class="'fmt-' + name" :style="formatStyle(name, !!compact)">
    <span
      role="img"
      :aria-label="formats[name][0]"
      :title="formats[name][0]"
      :style="{ '--mask': markURL(icons['./assets/formats/' + name + '.svg']) }"
    />
  </span>
</template>
<style scoped>
.format-mark {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  vertical-align: middle;
  height: var(--format-height);
  margin-block: var(--format-margin);
  transform: var(--format-translate);
  width: var(--format-width);
  line-height: 1;
}
.format-mark > span {
  display: block;
  flex: none;
  width: var(--format-zoom);
  height: var(--format-canvas);
  background-color: var(--mark-ink);
  -webkit-mask: var(--mask) center / contain no-repeat;
  mask: var(--mask) center / contain no-repeat;
}
.fmt-dtsx {
  overflow: hidden;
}
</style>
