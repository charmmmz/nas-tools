<script setup lang="ts">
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
    <img
      :src="icons['./assets/formats/' + name + '.svg']"
      :alt="formats[name][0]"
      :title="formats[name][0]"
      draggable="false"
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
.format-mark img {
  display: block;
  width: 100%;
  height: auto;
  object-fit: contain;
  max-width: none;
  filter: brightness(0) invert(var(--format-tone, 0));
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
.fmt-dtsx {
  --format-width: 4.15em;
  height: 1.56em;
  overflow: hidden;
}
.fmt-dtsx img {
  width: 119%;
  flex: none;
}
.fmt-plus {
  --format-width: 3.8em;
}
.fmt-ma {
  --format-width: 5.06em;
}
.fmt-imax {
  --format-width: 4.4em;
}
.fmt-hdr {
  --format-width: 3.2em;
}
.fmt-uhd {
  --format-width: 3.69em;
}
</style>
