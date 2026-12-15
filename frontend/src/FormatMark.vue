<script setup lang="ts">
import { markURL } from './providerMarks'
import { formats, type Mark } from './library'

defineProps<{ name: Mark }>()
const icons = import.meta.glob<string>('./assets/formats/*.svg', {
  eager: true,
  import: 'default',
  query: '?url',
})
</script>
<template>
  <span class="format-mark" :class="'fmt-' + name">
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
  height: 1em;
  width: var(--format-width);
  line-height: 1;
}
.format-mark > span {
  display: block;
  width: 100%;
  height: 100%;
  background-color: var(--mark-ink);
  -webkit-mask: var(--mask) center / contain no-repeat;
  mask: var(--mask) center / contain no-repeat;
}
.fmt-vision {
  --format-width: 6.74em;
}
.fmt-atmos {
  --format-width: 7.08em;
}
.fmt-thd {
  --format-width: 7.53em;
}
.fmt-dd {
  --format-width: 6.9em;
}
.fmt-ddp {
  --format-width: 8.94em;
}
.fmt-thdatmos {
  --format-width: 11.54em;
}
.fmt-ddpatmos {
  --format-width: 12.93em;
}
/* Align the visible lettering with Dolby Vision at each badge size. */
.fmt-dtsx {
  --format-width: 4.15em;
  height: 1.56em;
  overflow: hidden;
  transform: translateY(-0.14em);
}
.fmt-dtsx > span {
  width: 119%;
  height: 4.94em;
  flex: none;
}
.fmt-plus {
  --format-width: 3.8em;
}
.fmt-ma {
  --format-width: 5.06em;
  height: 1.75em;
  transform: translateY(0.05em);
}
.fmt-imax {
  --format-width: 4.4em;
  height: 2.5em;
  transform: translateY(0.08em);
}
.fmt-hdr {
  --format-width: 3.2em;
}
.fmt-uhd {
  --format-width: 3.69em;
}
</style>
