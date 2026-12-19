<script setup lang="ts">
defineProps<{ theme: 'light' | 'dark' }>()
</script>

<template>
  <span class="lettering" aria-hidden="true">
    <img :src="'/static/img/row9/wordmark-' + theme + '.webp'" alt="" />
  </span>
</template>

<style scoped>
/* Use the same portion of the wordmark as CinemaLettering on iOS. */
.lettering { display: block; position: relative; overflow: hidden; height: var(--lettering-height); aspect-ratio: 2.31 }
img { position: absolute; right: 0; height: 100%; width: auto; max-width: none }
</style>
