<script setup lang="ts">
import { computed, ref } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { Heart, ListPlus, ListMinus } from '@lucide/vue'
import { allowed, request, title, type Film } from './api'
import { useDiscoverySettings } from './discoverySettings'
import { bookmarkKey } from './discoverModel'
import ResourceModal from './ResourceModal.vue'
const props = defineProps<{ film: Film; libraryOnly?: boolean }>()
const { settings, busy, message, saved, toggle, change } = useDiscoverySettings()
const cache = useQueryClient()
const saveable = computed(
  () =>
    !props.libraryOnly &&
    /^(?:local:[\w-]{1,100}|(?:MOV|TV):(?:BG:|DB:)?\d{1,16})$/.test(bookmarkKey(props.film)),
)
const emby = computed(
  () =>
    props.film.media_server === 'emby' &&
    props.film.item_id &&
    props.film.type !== 'TV' &&
    !props.film.progress_percent,
)
const queued = computed(() => settings.value?.queue?.some((f) => f.item_id === props.film.item_id))
const jellyfin = computed(
  () =>
    allowed('我的媒体库') &&
    props.film.media_server === 'jellyfin' &&
    !!props.film.item_id &&
    !!props.film.local &&
    (!props.film.progress_percent || queued.value),
)
const { data: profile } = useQuery({
  queryKey: computed(() => ['discover-viewer', settings.value?.revision]),
  queryFn: ({ signal }) =>
    request<{ personalized: boolean; server: string; name: string }>('viewing', signal),
  enabled: computed(() => !!settings.value && (!!emby.value || !!jellyfin.value)),
  staleTime: 60000,
})
const personal = computed(
  () => jellyfin.value && profile.value?.personalized && profile.value.server === 'jellyfin',
)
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
  <div v-if="saveable || remote || personal" class="personal-actions">
    <button
      v-if="saveable"
      class="fd-link"
      :aria-pressed="saved(film)"
      :disabled="busy || !settings"
      @click="toggle(film)"
    >
      <Heart />{{ saved(film) ? '已收藏' : '收藏' }}
    </button>
    <button v-if="!result && remote" class="fd-link" :disabled="!settings || adding" @click="confirm = true">
      <ListPlus />加入 Emby 继续观看
    </button>
    <button
      v-if="personal"
      :class="libraryOnly ? 'lib-action' : 'fd-link'"
      :disabled="busy || !settings"
      @click="change(queued ? 'dequeue' : 'queue', { key: 'local:' + film.item_id })"
    >
      <ListMinus v-if="queued" /><ListPlus v-else />{{ queued ? '移出个人清单' : '加入继续观看' }}
      <small v-if="libraryOnly && !queued">个人清单</small>
    </button>
    <small v-if="personal" class="personal-note">仅保存在 Row 9 个人清单，Jellyfin 播放进度不变。</small>
    <span v-if="message" role="alert">{{ message }}</span>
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
          {{ adding ? '正在加入…' : '确认加入' }}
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
.personal-note {
  width: 100%;
  color: var(--quiet);
  font-size: 12px;
  margin: -9px 0 8px;
}
.personal-actions [aria-pressed='true'] svg {
  stroke: var(--signal);
  fill: var(--signal);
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
