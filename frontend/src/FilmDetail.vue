<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, shallowRef } from 'vue'
import { type Film } from './api'
import type { FilmTab } from './filmDetail'
import FilmPanel from './FilmPanel.vue'

const props = defineProps<{
  film: Film
  inline?: boolean
  start?: FilmTab
  full?: boolean
  dismissible?: boolean
  pending?: boolean
  message?: string
}>()
const emit = defineEmits<{ close: []; dismiss: []; resolution: [value: string];target:[film:Film] }>()
const media = matchMedia('(max-width:800px)')
const mobile = ref(media.matches)
const expanded = ref(!!props.full)
const trail = shallowRef<Film[]>([])
const current = computed(() => trail.value.at(-1) || props.film)
const panel = ref<InstanceType<typeof FilmPanel>>()
const container = ref<HTMLElement>()
const half = computed(() => mobile.value && !expanded.value)
function resize() {
  // A resize must not unmount the selected tab by switching to the half sheet.
  if (media.matches) expanded.value = true
  mobile.value = media.matches
}
media.addEventListener('change', resize)
onUnmounted(() => media.removeEventListener('change', resize))
function top() {
  nextTick(() => {
    const target = container.value
    if (!target) return
    const dialog = target.closest('dialog')
    if (dialog) dialog.scrollTop = 0
    else if (target.getBoundingClientRect().top < 0) target.scrollIntoView({ block: 'start' })
    target.querySelector<HTMLElement>('.fd-exit')?.focus({ preventScroll: true })
  })
}
function expand(value: boolean) {
  expanded.value = value
  top()
}
function related(film: Film) {
  trail.value = [...trail.value.slice(-8), film]
  top()
}
function previous() {
  trail.value = trail.value.slice(0, -1)
  top()
}
function back() {
  if (panel.value?.back()) return
  if (trail.value.length) previous()
  else if (expanded.value) expand(false)
  else emit('close')
}
defineExpose({ back, manageSubscription:()=>panel.value?.manageSubscription() })
</script>
<template>
  <div
    class="film-detail"
    ref="container"
    :class="{ 'detail-wide': expanded, 'detail-half': half, 'detail-inline': inline }"
    @keydown.esc.stop.prevent="back"
  >
    <FilmPanel
      ref="panel"
      :key="current.key + ':' + trail.length"
      :seed="current"
      :has-back="!!trail.length"
      :expanded="expanded"
      :mobile="mobile"
      :half="half"
      :start="!trail.length ? start : '概览'"
      :dismissible="dismissible && !trail.length"
      :pending="pending"
      :message="message"
      @expand="expand"
      @close="emit('close')"
      @previous="previous"
      @related="related"
      @target="emit('target',$event)"
      @dismiss="emit('dismiss')"
      @resolution="!trail.length && emit('resolution', $event)"
    />
  </div>
</template>
<style src="./filmDetail.css"></style>
