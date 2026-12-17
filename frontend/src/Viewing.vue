<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import ProviderMark from './ProviderMark.vue'
import { onMounted, ref } from 'vue'
import { ChevronRight } from '@lucide/vue'
import { request, session } from './api'

type Profile = { name: string; server: string; bound: boolean; enabled: boolean }
const profile = ref<Profile>()
const error = ref('')
const pending = ref(false)
async function update(enabled?: boolean) {
  if (pending.value) return
  pending.value = true
  error.value = ''
  try {
    profile.value = await request<Profile>(
      'viewing',
      undefined,
      enabled === undefined ? undefined : { enabled },
    )
    // Drop all cached film details, previous feedback tokens and user-specific queries.
    if (enabled !== undefined) window.location.reload()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '暂时无法读取观看设置'
  } finally {
    pending.value = false
  }
}
onMounted(() => update())
</script>

<template>
  <section class="viewing" aria-label="观看与推荐">
    <div v-if="profile" class="r9-entry">
      <ProviderMark :name="profile.server" />
      {{ profile.server === 'jellyfin' ? 'Jellyfin' : profile.server === 'emby' ? 'Emby' : profile.server }}
      <small>{{ profile.name || (profile.bound ? '绑定暂不可用' : '未绑定') }}</small>
    </div>
    <button
      v-if="profile?.bound"
      class="r9-entry"
      type="button"
      role="switch"
      :aria-checked="profile.enabled"
      :disabled="pending || (!profile.name && !profile.enabled)"
      @click="update(!profile.enabled)"
    >
      使用我的观看历史<span class="switch"></span>
    </button>
    <RouterLink v-if="profile && session.admin" to="/manage?item=users" class="r9-entry"
      >分配账号 <ChevronRight
    /></RouterLink>
    <p v-if="error" role="alert">{{ error }} <button @click="update()">重试</button></p>
    <p v-else-if="profile?.name">
      {{
        profile.enabled
          ? '已开启续播和个性化推荐，已看电影会从热门榜中排除。'
          : '未使用观看历史。开启后可继续观看并过滤已看影片。'
      }}
    </p>
    <p v-else-if="profile">
      当前不使用观看历史。{{
        profile.bound ? '请检查媒体账号是否仍然可用。' : '由管理员在用户管理中分配观看账号。'
      }}
    </p>
    <p v-else><LoadingStatus label="正在读取个人设置" /></p>
  </section>
</template>
