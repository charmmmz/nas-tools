<script setup lang="ts">
import { ref } from 'vue'
import { backdrop, type Film } from './api'
import Poster from './Poster.vue'

defineProps<{ item: Film }>()
const failed = ref(false)
const ready = ref(false)
</script>
<template>
  <div class="scene" aria-hidden="true">
    <div class="orbit-lines"></div>
    <div class="print" v-if="!backdrop(item) || failed"><Poster :src="item.image" /></div>
    <img
      v-else
      class="shot"
      :class="{ ready }"
      :src="backdrop(item)"
      alt=""
      @load="ready = true"
      @error="failed = true"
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
  object-position: 50% 40%;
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
