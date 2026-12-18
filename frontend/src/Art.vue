<script setup lang="ts">
import FramedStill from './FramedStill.vue'
import { computed, ref } from 'vue'
import { backdrop, type Film } from './api'
import Poster from './Poster.vue'

const props = defineProps<{ item: Film; fallback?: Film }>()
const failed = ref(new Set<string>())
const ready = ref(false)
// Keep the artwork the user opened, even when the catalog supplies a different backdrop.
const source = computed(() => {
  const primary = backdrop(props.item)
  if (primary && !failed.value.has(primary)) return primary
  const alternate = props.fallback && backdrop(props.fallback)
  return alternate && !failed.value.has(alternate) ? alternate : ''
})
function onError() {
  failed.value.add(source.value)
  ready.value = false
}
</script>
<template>
  <div class="scene" aria-hidden="true">
    <div class="orbit-lines"></div>
    <div class="print" v-if="!source"><Poster :src="item.image || fallback?.image" /></div>
    <FramedStill
      v-else
      class="shot"
      :class="{ ready }"
      :src="source"
      mode="cover"
      @load="ready = true"
      @error="onError"
    />
  </div>
</template>
<style scoped>
.scene {
  position: absolute;
  inset: 0;
  overflow: hidden;
  background: radial-gradient(ellipse at 78% 10%, #656f72, #21292e 83%);
}
.shot {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
  opacity: 0;
  transition: opacity 0.32s;
}
.shot.ready {
  opacity: 1;
}
.orbit-lines {
  position: absolute;
  left: -22%;
  top: 22%;
  width: 147%;
  height: 53%;
  transform: rotate(-23deg);
  border-radius: 50%;
  border: 1px solid #fff2;
}
.orbit-lines::after {
  content: '';
  position: absolute;
  inset: -11%;
  border: 1px solid #fff3;
  border-radius: 50%;
  transform: rotate(12deg);
}
.print {
  height: 64%;
  aspect-ratio: 2/3;
  position: absolute;
  right: 12%;
  top: 10%;
  box-shadow: 0 20px 52px #0005;
  transform: rotate(5deg);
  border-radius: 6px;
  overflow: hidden;
}
.print :deep(img),
.print :deep(.placeholder) {
  width: 100%;
  height: 100%;
}
@media (max-width: 800px) {
  .print {
    height: 45%;
    right: 19%;
  }
}
</style>
