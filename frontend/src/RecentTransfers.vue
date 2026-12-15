<script setup lang="ts">
import { ref, computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { FileCheck2, ChevronRight } from '@lucide/vue'
import { request, session } from './api'
import Notice from './Notice.vue'
import ResourceModal from './ResourceModal.vue'
type Transfer = {
  id: number
  title: string
  year?: string
  episode?: string
  filename?: string
  mode?: string
  date: string
}
const page = ref(1),
  word = ref(''),
  draft = ref(''),
  selected = ref<Transfer>(),
  confirm = ref(false),
  pending = ref(false),
  message = ref('')
const { data, error, isFetching, refetch } = useQuery({
  queryKey: computed(() => ['history', word.value, page.value] as const),
  queryFn: ({ signal, queryKey: [, q, n] }) =>
    request<{ items: Transfer[]; more: boolean; total: number }>(
      'history?page=' + n + '&q=' + encodeURIComponent(q),
      signal,
    ),
  staleTime: 0,
  refetchOnWindowFocus: true,
})
async function remove() {
  if (!selected.value || pending.value) return
  if (!confirm.value) {
    confirm.value = true
    return
  }
  pending.value = true
  try {
    const { id, date, filename } = selected.value
    await request('history/remove', undefined, { id, date, filename })
    selected.value = undefined
    if (data.value?.items.length === 1 && page.value > 1) page.value--
    else await refetch()
  } catch (e) {
    message.value = (e as Error).message
  } finally {
    pending.value = false
  }
}
</script>
<template>
  <section class="r9-main">
    <form
      class="r9-line"
      @submit.prevent="
        () => {
          page = 1
          word = draft.trim()
        }
      "
    >
      <input
        style="flex: 1"
        type="search"
        placeholder="搜索作品或源文件名"
        aria-label="搜索整理记录"
        v-model="draft"
        maxlength="100"
      />
      <button class="alternate">搜索</button>
    </form>
    <Notice
      v-if="!data?.items.length || error"
      :busy="isFetching"
      :error="error"
      empty="未找到整理记录"
      @retry="refetch()"
    />
    <button
      v-for="item of data?.items"
      :key="item.id"
      class="r9-entry"
      @click="
        () => {
          selected = item
          confirm = false
          message = ''
        }
      "
    >
      <FileCheck2 /><span
        ><strong>{{ [item.title || '未命名', item.year, item.episode].filter(Boolean).join(' · ') }}</strong
        ><br /><small>{{ item.filename }}</small
        ><br /><small>{{ [item.mode, item.date].filter(Boolean).join(' · ') }}</small></span
      ><ChevronRight />
    </button>
    <div v-if="data" class="r9-line">
      <button class="link" :disabled="page === 1" @click="page--">上一页</button
      ><small>第 {{ page }} 页 · 共 {{ data.total }} 条</small
      ><button class="link" :disabled="!data.more" @click="page++">下一页</button>
    </div>
    <ResourceModal
      v-if="selected"
      :title="confirm ? '移除这条共享记录？' : '整理记录'"
      @close="selected = undefined"
    >
      <strong>{{ selected.title }} {{ selected.episode }}</strong>
      <p style="overflow-wrap: anywhere">{{ selected.filename }}</p>
      <small>{{ selected.mode }} · {{ selected.date }}</small>
      <p v-if="confirm">记录移除后无法恢复。片库文件和下载任务会保留。</p>
      <p v-if="message" role="alert">{{ message }}</p>
      <div v-if="session.admin" class="r9-line">
        <button class="link" @click="selected = undefined">取消</button
        ><button class="alternate" @click="remove" :disabled="pending">
          {{ confirm ? '确认移除' : '移除记录' }}
        </button>
      </div>
    </ResourceModal>
  </section>
</template>
