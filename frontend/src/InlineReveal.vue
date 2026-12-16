<script setup lang="ts">
defineProps<{ open: boolean; inline?: boolean }>()
</script>

<template>
  <Transition
    name="inline"
    @before-leave="el => el.setAttribute('inert', '')"
    @before-enter="el => el.removeAttribute('inert')"
  >
    <component :is="inline ? 'span' : 'div'" v-if="open" class="inline-reveal">
      <component :is="inline ? 'span' : 'div'"><slot /></component>
    </component>
  </Transition>
</template>
