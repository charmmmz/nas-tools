<script setup lang="ts">
import { computed } from 'vue'
import { markURL, providerKey } from './providerMarks'

const props = defineProps<{ name: string }>()
const assets = import.meta.glob<string>('./assets/providers/*.{svg,png}', {
  eager: true,
  import: 'default',
  query: '?url',
})
const image = computed(() => {
  const id = providerKey(props.name)
  return assets['./assets/providers/' + id + (id === 'jellyfin' ? '.png' : '.svg')]
})
</script>

<template>
  <span v-if="image" class="provider-mark" aria-hidden="true" :style="{ '--mask': markURL(image) }"></span>
</template>

<style scoped>
.provider-mark {
  display: inline-block;
  flex: none;
  width: var(--provider-size, 18px);
  height: var(--provider-size, 18px);
  vertical-align: middle;
  background-color: var(--mark-ink);
  -webkit-mask: var(--mask) center / contain no-repeat;
  mask: var(--mask) center / contain no-repeat;
}
</style>
