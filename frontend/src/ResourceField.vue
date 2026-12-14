<script setup lang="ts">
import {
  AudioLines,
  Scan,
  SunMedium,
  Disc3,
  ArrowUpFromLine,
  Captions,
  HardDrive,
  Clapperboard,
  RadioTower,
} from '@lucide/vue'
import { labels, type Field } from './resourceScore'
defineProps<{ field: Field }>()
const icons = {
  audio: AudioLines,
  res: Scan,
  hdr: SunMedium,
  source: Disc3,
  seeds: ArrowUpFromLine,
  subs: Captions,
  size: HardDrive,
  codec: Clapperboard,
  site: RadioTower,
}
</script>
<template>
  <span class="field"><component :is="icons[field]" />{{ labels[field] }}</span>
</template>
<style scoped>
.field {
  display: inline-flex;
  gap: 8px;
  align-items: center;
}
.field svg {
  width: 16px;
  height: 16px;
}
@media (max-width: 530px) {
  .field svg {
    display: none;
  }
}
</style>
