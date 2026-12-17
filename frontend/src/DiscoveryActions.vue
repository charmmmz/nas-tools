<script setup lang="ts">
import { computed, ref } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { ListPlus } from '@lucide/vue'
import { request, title, type Film } from './api'
import { useDiscoverySettings } from './discoverySettings'
import ResourceModal from './ResourceModal.vue'
const props = defineProps<{ film: Film }>()
const { settings } = useDiscoverySettings()
const cache = useQueryClient()
const emby = computed(
  () =>
    props.film.media_server === 'emby' &&
    props.film.item_id &&
    props.film.type !== 'TV' &&
    !props.film.progress_percent,
)
const { data: profile } = useQuery({
  queryKey: computed(() => ['discover-viewer', settings.value?.revision]),
  queryFn: ({ signal }) =>
    request<{ personalized: boolean; server: string; name: string }>('viewing', signal),
  enabled: computed(() => !!settings.value && !!emby.value),
  staleTime: 60000,
})
const remote = computed(() => emby.value && profile.value?.personalized && profile.value.server === 'emby')
const confirm = ref(false)
const adding = ref(false)
const result = ref('')
const failure = ref('')
async function add() {
  if (!settings.value || adding.value) return
  adding.value = true
  failure.value = ''
  try {
    const response = await request<{ already: boolean }>('discover/resume', undefined, {
      item_id: String(props.film.item_id),
      revision: settings.value.revision,
    })
    result.value = response.already ? '已在继续观看中' : '已加入 Emby 继续观看'
    confirm.value = false
    cache.invalidateQueries({ queryKey: ['discover'] })
  } catch (error) {
    failure.value = (error as Error).message
  } finally {
    adding.value = false
  }
}
</script>
<template>
  <div v-if="remote" class="personal-actions">
    <button v-if="!result" class="fd-link" :disabled="!settings || adding" @click="confirm = true">
      <ListPlus />加入 Emby 继续观看
    </button>
    <span v-if="result" role="status">{{ result }}</span>
    <ResourceModal v-if="confirm" title="加入继续观看" @close="confirm = false">
      <p>
        将在 Emby 账号 {{ profile?.name }} 中为《{{
          title(film)
        }}》写入一小段进度及当前播放时间。已有进度会保留，已看完的影片会跳过。
      </p>
      <p v-if="failure" role="alert">{{ failure }}</p>
      <footer>
        <button class="alternate" @click="confirm = false">取消</button
        ><button class="primary" :disabled="adding" @click="add">
          {{ adding ? '加入中…' : '确认加入' }}
        </button>
      </footer>
    </ResourceModal>
  </div>
</template>
<style scoped>
.personal-actions,
.personal-actions footer {
  display: flex;
  gap: 14px;
  align-items: center;
  flex-wrap: wrap;
}
.personal-actions .fd-link {
  min-height: 39px;
}
.personal-actions span {
  color: var(--quiet);
  font-size: 13px;
}
.personal-actions [role='alert'] {
  color: var(--signal);
}
.personal-actions p {
  max-width: 375px;
  line-height: 1.8;
}
.personal-actions footer {
  justify-content: flex-end;
  margin-top: 20px;
}
</style>
