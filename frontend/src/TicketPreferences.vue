<script setup lang="ts">
import { reactive } from 'vue'
import ResourceModal from './ResourceModal.vue'
import { genres, lengths, moods, type DrawPreferences } from './tonight'

const props = defineProps<{ initial: DrawPreferences }>()
defineEmits<{ close: []; apply: [choice: DrawPreferences] }>()
const draft = reactive({ ...props.initial })
const filters = [
  { key: 'duration', label: '片长', options: lengths },
  { key: 'genre', label: '类型', options: Object.keys(genres) },
  { key: 'mood', label: '氛围', options: Object.keys(moods) },
] as const
</script>

<template>
  <ResourceModal title="调整偏好" @close="$emit('close')">
    <form @submit.prevent="$emit('apply', { ...draft })">
      <fieldset v-for="filter in filters" :key="filter.key">
        <legend>{{ filter.label }}</legend>
        <div>
          <label v-for="option in filter.options" :key="option">
            <input type="radio" :name="filter.key" :value="option" v-model="draft[filter.key]" />
            {{ option }}
          </label>
        </div>
      </fieldset>
      <footer>
        <button type="button" @click="$emit('close')">取消</button>
        <button type="submit">抽三张票</button>
      </footer>
    </form>
  </ResourceModal>
</template>

<style scoped>
form { display: grid; gap: 23px }
fieldset { min-width: 0; padding: 0; margin: 0; border: 0 }
legend { font: 650 21px/1.3 var(--serif); margin-bottom: 10px; padding: 0 }
div, footer { display: flex; gap: 8px; flex-wrap: wrap }
label, button { padding: 0 14px; min-height: 44px; border-radius: 30px; font-weight: 520 }
label { display: inline-flex; align-items: center; background: var(--wash); position: relative; cursor: pointer }
input { position: absolute; inset: 0; margin: 0; opacity: 0; cursor: pointer }
label:has(:focus-visible) { outline: 2px solid var(--signal); outline-offset: 2px }
label:has(:checked), button[type=submit] { background: var(--ink); color: var(--paper) }
footer { position: sticky; bottom: 0; padding-block: 8px; background: var(--panel) }
button[type=submit] { flex: 1 }
</style>
