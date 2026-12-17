<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { ArrowUpRight, FileDown } from '@lucide/vue'
import { request, session } from './api'
import type { Candidate } from './resourceScore'
import ResourceModal from './ResourceModal.vue'
import Notice from './Notice.vue'

const props = defineProps<{ search: string; item: Candidate }>()
const emit = defineEmits<{ close: [] }>()
const { row } = props.item
const path = 'searches/' + props.search + '/item/' + row.id
const busy = ref(false),
  failure = ref(''),
  consent = ref(false)
const controller = new AbortController()
onBeforeUnmount(() => controller.abort())
const { data, error, isPending, refetch } = useQuery({
  queryKey: ['resource-source', session.scope, props.search, row.id],
  queryFn: ({ signal }) => request<{ url: string; file: boolean }>(path, signal, { action: 'details' }),
  gcTime: 0,
})
async function download() {
  if (!consent.value || busy.value) return
  busy.value = true
  failure.value = ''
  const timeout = setTimeout(() => controller.abort(), 30000)
  try {
    const res = await fetch('/api/web/' + path, {
      method: 'POST',
      credentials: 'same-origin',
      signal: controller.signal,
      headers: { 'X-UI-CSRF': session.csrf, 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'file' }),
    })
    if (!res.ok || !res.headers.get('Content-Type')?.startsWith('application/x-bittorrent'))
      throw new Error((await res.json().catch(() => null))?.msg || '无法下载，请重新打开详情')
    const file = await res.blob()
    if (controller.signal.aborted) return
    const href = URL.createObjectURL(file)
    const link = document.createElement('a')
    link.href = href
    link.download = row.torrent_name.replace(/[^\p{L}\p{N}._ -]/gu, '_').slice(0, 80) + '.torrent'
    link.click()
    setTimeout(() => URL.revokeObjectURL(href), 30000)
    emit('close')
  } catch (e) {
    failure.value = controller.signal.aborted ? '下载超时，请重新打开详情' : (e as Error).message
  } finally {
    clearTimeout(timeout)
    busy.value = false
  }
}
</script>
<template>
  <ResourceModal title="种子详情" @close="emit('close')">
    <div class="source-info">
      <strong>{{ row.torrent_name }}</strong>
      <p>{{ row.site }} · {{ item.specs.size }} · {{ item.specs.seeds }} 人做种</p>
      <Notice loading-label="正在读取资源详情" v-if="!data" :error="error" :busy="isPending" @retry="refetch()" />
      <template v-else>
        <a v-if="data.url" class="link" :href="data.url" target="_blank" rel="noopener noreferrer"
          >在原站查看 <ArrowUpRight
        /></a>
        <template v-if="data.file">
          <label><input type="checkbox" v-model="consent" />文件可能含个人站点标识，仅供本人使用。</label>
          <button class="primary" :disabled="!consent || busy" @click="download">
            <FileDown />{{ busy ? '获取中…' : '下载种子文件' }}
          </button>
        </template>
        <p v-else>当前来源或账号不支持下载种子文件。</p>
      </template>
      <p role="alert" v-if="failure">{{ failure }}</p>
    </div>
  </ResourceModal>
</template>
<style scoped>
.source-info {
  display: grid;
  gap: 14px;
  max-width: 420px;
  overflow-wrap: anywhere;
}
.source-info label {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--quiet);
}
.source-info input {
  accent-color: var(--signal);
}
</style>
