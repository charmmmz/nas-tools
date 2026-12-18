<script setup lang="ts">
import type { StreamField } from './filmDetail'

defineProps<{ fields: StreamField[]; original?: string }>()
</script>

<template>
  <div class="stream-fields">
    <dl v-if="fields.length" class="stream-grid">
      <div v-for="(cell, i) in fields" :key="cell.label + i">
        <dt>{{ cell.label }}</dt>
        <dd>{{ cell.value }}<span v-if="cell.unit">&nbsp;{{ cell.unit }}</span></dd>
      </div>
    </dl>
    <div v-if="original" class="stream-original">{{ original }}</div>
  </div>
</template>

<style scoped>
.stream-fields {
  container-type: inline-size;
  width: 100%;
  min-width: 0;
  color: var(--ink);
  user-select: text;
  overflow-wrap: anywhere;
  text-align: left;
}
.stream-grid {
  display: grid;
  grid-template-columns: 1.07fr 1fr 1fr;
  margin: 0;
  row-gap: 16px;
  padding-block: 16px;
}
.stream-grid > div { min-width: 0; padding-inline-end: 4px; }
.stream-grid > div:not(:nth-child(3n + 1)) {
  border-inline-start: 1px solid var(--line);
  padding-inline-start: clamp(7px, 3.8cqw, 18px);
}
.stream-grid dt, .stream-original {
  color: var(--quiet);
  font-size: clamp(12px, 3.7cqw, 13px);
  line-height: 1.3;
}
.stream-grid dd {
  margin: 5px 0 0;
  font-weight: 550;
  font-size: clamp(13px, 4.55cqw, 16px);
  font-variant-numeric: tabular-nums;
  line-height: 1.25;
  letter-spacing: -.02em;
}
.stream-grid dd span { font-size: .79em; color: var(--quiet); font-weight: 450; letter-spacing: normal; }
.stream-original { padding-block: 12px; white-space: normal; }
.stream-grid + .stream-original { padding-top: 0; }
@container (max-width: 286px) {
  .stream-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .stream-grid > div:nth-child(odd) { padding-inline-start: 0; border: none; }
  .stream-grid > div:nth-child(even) { padding-inline-start: 9px; border-inline-start: 1px solid var(--line); }
}
@container (max-width: 190px) {
  .stream-grid { display: flex; flex-direction: column; }
  .stream-grid > div:nth-child(n) { padding-inline-start: 0; border: none; }
}
</style>
