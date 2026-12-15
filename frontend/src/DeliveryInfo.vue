<script setup lang="ts">
import type { DeliveryPlan } from './activity'
defineProps<{ plan: DeliveryPlan }>()
</script>

<template>
  <dl class="delivery">
    <dt>来源</dt>
    <dd>{{ plan.origin }}</dd>
    <template v-if="plan.directory">
      <dt>保存位置</dt>
      <dd>{{ plan.directory }}</dd>
    </template>
    <dt>入库方式</dt>
    <dd>
      {{
        plan.method === 'link'
          ? '自动硬链接 · 保留下载源和已有版本'
          : plan.method === 'save'
            ? '仅下载 · 不自动入库'
            : '待核对'
      }}
    </dd>
    <template v-if="plan.destination">
      <dt>预计位置</dt>
      <dd>{{ plan.destination }}</dd>
    </template>
  </dl>
</template>

<style scoped>
.delivery {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  gap: 10px 18px;
  font-size: 13px;
  line-height: 1.6;
  border-block-start: 1px solid var(--line);
  margin: 12px 0;
  padding: 14px 0 2px;
}
.delivery dt {
  color: var(--quiet);
}
.delivery dd {
  margin: 0;
  overflow-wrap: anywhere;
  text-align: end;
}
</style>
