<script setup lang="ts">
import { defineAsyncComponent, onBeforeUnmount } from 'vue'
import { RotateCcw } from '@lucide/vue'
import ResourceModal from './ResourceModal.vue'
import {
  appearance,
  beginAppearancePreview,
  finishAppearancePreview,
  density,
  families,
  motion,
  preset,
  resetAppearance,
  setTheme,
  type Mode,
} from './appearance'
const Discover = defineAsyncComponent(() => import('./Discover.vue'))
const emit = defineEmits<{ done: [keep: boolean] }>()
beginAppearancePreview()
function done(keep = false) {
  finishAppearancePreview(keep)
  emit('done', keep)
}
onBeforeUnmount(() => finishAppearancePreview())
</script>
<template>
  <Teleport to="body">
    <ResourceModal title="发现页预览" class="preview-appearance" @close="done()">
      <div class="preview-actions">
        <select
          aria-label="预览主题"
          :value="appearance.theme"
          @change="setTheme(($event.target as HTMLSelectElement).value as Mode)"
        >
          <option value="auto">自动</option>
          <option value="light">浅色</option>
          <option value="dark">深色</option>
        </select>
        <select
          aria-label="预览配色"
          :value="appearance.dark ? appearance.darkPreset : appearance.lightPreset"
          @change="preset(Number(($event.target as HTMLSelectElement).value))"
        >
          <option v-for="(label, index) of families[Number(appearance.dark)]" :key="index" :value="index">
            {{ label }}
          </option>
        </select>
        <label><input type="checkbox" :checked="appearance.compact" @change="density" />紧凑列表</label>
        <label><input type="checkbox" :checked="appearance.reduce" @change="motion" />减少动效</label>
      </div>
      <div class="preview-window" tabindex="0" role="region" aria-label="只读预览，可滚动查看">
        <Discover preview />
      </div>
      <div class="preview-actions">
        <button class="link" @click="resetAppearance()"><RotateCcw />恢复默认</button>
        <button class="link" @click="done()">取消</button>
        <button class="primary" @click="done(true)">应用外观</button>
      </div>
    </ResourceModal>
  </Teleport>
</template>
<style scoped>
.preview-appearance {
  width: min(1200px, calc(100% - 28px));
  background: var(--paper);
}
.preview-window {
  overflow: auto;
  max-height: clamp(220px, calc(92dvh - 220px), 760px);
  overscroll-behavior: contain;
  padding: 18px 10px;
  border-block: 1px solid var(--line);
}
.preview-actions,
.preview-actions label {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.preview-actions {
  gap: 8px 18px;
  margin-block: 12px 0;
}
.preview-actions:first-of-type {
  margin: 0 0 12px;
}
.preview-actions label,
.preview-actions button {
  min-height: 42px;
}
.preview-actions button:first-child {
  margin-right: auto;
}
.preview-actions .primary {
  border-radius: 26px;
}
.preview-actions select {
  min-height: 42px;
  background: var(--wash);
  color: var(--ink);
  border: none;
  border-radius: 12px;
  padding: 6px 12px;
  font: inherit;
}
.preview-actions input {
  accent-color: var(--signal);
}
@media (max-width: 570px) {
  .preview-actions {
    gap: 6px;
    font-size: 13px;
  }
  .preview-actions select {
    font-size: 16px;
    flex: 1;
  }
  .preview-actions label {
    width: 48%;
  }
  .preview-actions .primary {
    padding-inline: 13px;
  }
  .preview-window {
    max-height: clamp(205px, calc(92dvh - 252px), 600px);
    padding-inline: 0;
  }
}
</style>
