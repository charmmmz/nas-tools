<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import { ref } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { request } from './api'
import type { Board, Rules, Sub } from './following'
import FollowEditor from './FollowEditor.vue'
import './following.css'

const props = defineProps<{ kind: string; mid: string; season: number; rid: number }>()
const emit = defineEmits<{ close: [] }>()
const busy = ref(false)
const failure = ref('')
const cache = useQueryClient()
// Pin the revision shown when opening the editor, including across background refreshes.
const {
  data: work,
  isPending,
  error,
  refetch,
} = useQuery({
  queryKey: ['film-rule', props.kind, props.mid, props.season, props.rid],
  gcTime: 0,
  staleTime: Infinity,
  queryFn: async ({ signal }) => {
    const board = await request<Board>('following/board', signal)
    const sub = board.items.find(
      (x) =>
        x.type === props.kind && x.tmdbid === props.mid && x.rid === props.rid && x.season === props.season,
    )
    if (!sub) throw new Error('订阅已变化，请返回详情刷新后重试。')
    return sub
  },
})
async function save(sub: Sub, rules: Rules) {
  if (busy.value) return
  busy.value = true
  failure.value = ''
  try {
    await request('following/change', undefined, {
      operation: 'edit',
      type: sub.type,
      rid: sub.rid,
      revision: sub.revision,
      rules,
    })
    await Promise.all(
      ['following', 'film-subscriptions', 'films', 'subscriptions'].map((name) =>
        cache.invalidateQueries({ queryKey: [name] }),
      ),
    )
    emit('close')
  } catch (e) {
    failure.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <section class="follow-page" aria-label="订阅条件">
    <div class="follow-body" style="min-height: 0">
      <p v-if="isPending"><LoadingStatus label="正在核对订阅" /></p>
      <p v-else-if="error" role="alert">{{ error.message }} <button @click="refetch()">重试</button></p>
      <FollowEditor
        v-else-if="work"
        :key="work.revision"
        :work="work"
        :sub="work"
        :busy="busy"
        :adding="false"
        :seasons="[]"
        @save="save(work, $event)"
        @back="emit('close')"
      />
      <p v-if="failure" role="alert">{{ failure }}</p>
    </div>
  </section>
</template>
