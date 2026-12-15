<script setup lang="ts">
import type { Action } from './management'
import ResourceModal from './ResourceModal.vue'
defineProps<{ task: Action }>()
defineEmits<{ cancel: []; accept: [] }>()
</script>
<template>
  <ResourceModal :title="task.title" @close="$emit('cancel')">
    <div class="mg-dialog">
      <p>{{ task.description }}</p>
      <div class="mg-tools">
        <button class="alternate" @click="$emit('cancel')">取消</button>
        <button class="primary" @click="$emit('accept')">确认{{ task.title }}</button>
      </div>
    </div>
  </ResourceModal>
</template>
