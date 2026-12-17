<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import { ref } from 'vue'
import { ChevronRight } from '@lucide/vue'
import { request } from './api'

type Access = { name: string; domain: string; enabled: boolean; publishing: boolean; preferred: boolean }
const config = ref<Access>()
const pending = ref(false)
const message = ref('')
const failed = ref(false)
const changed = ref(false)

async function update(save: boolean) {
  if (pending.value) return
  pending.value = true
  failed.value = false
  message.value = ''
  try {
    const data = config.value
    config.value = await request<Access>('server-access', undefined, save && data
      ? { name: data.name.trim(), domain: data.domain.trim(), enabled: data.enabled }
      : undefined)
    changed.value = false
    if (save) message.value = '已保存服务器访问设置'
  } catch (error) {
    failed.value = true
    message.value = (error as Error).message
  } finally {
    pending.value = false
  }
}
function toggle(e: Event) {
  if ((e.target as HTMLDetailsElement).open && !changed.value) update(false)
}
</script>

<template>
  <details class="server-access" @toggle="toggle">
    <summary class="spec">服务器访问<ChevronRight /></summary>
    <form v-if="config" @submit.prevent="update(true)" @input="changed = true; message = ''">
      <fieldset :disabled="pending">
        <label>服务器名称<input v-model="config.name" type="text" required placeholder="Row 9" maxlength="63" autocomplete="off" /></label>
        <label>外网访问地址<input v-model="config.domain" placeholder="https://row9.example.com:8443"
          type="text" inputmode="url" autocapitalize="none" spellcheck="false" autocomplete="off" /></label>
        <p>与通知链接共用。请填写内外网均可访问的 HTTPS 地址。留空时，App 使用局域网地址。</p>
        <label class="discovery">允许局域网发现<input v-model="config.enabled" type="checkbox" role="switch" /></label>
        <p>开启后，同一网络的设备可以发现服务器名称和连接地址。访问片库仍需登录。</p>
        <template v-if="config.enabled && !changed">
          <p v-if="!config.publishing" class="warn">尚未开始广播。请检查网络接口和服务日志，仍可手动连接。</p>
          <p v-else-if="config.domain && !config.preferred" class="warn">当前外网地址仅用于通知。请改为完整的 HTTPS 地址供 App 登录。</p>
          <p v-else>正在通过 Bonjour 广播。若使用 Docker 桥接网络，手机可能收不到广播，仍可手动输入地址。</p>
        </template>
        <button type="submit">保存设置</button>
      </fieldset>
    </form>
    <p v-if="pending"><LoadingStatus label="正在更新设置" /></p>
    <p v-else-if="message" role="status" :class="{ warn: failed }">{{ message }}</p>
  </details>
</template>

<style scoped>
.server-access { border-bottom: 1px solid var(--line); }
summary { cursor: pointer; list-style: none; }
summary::-webkit-details-marker { display: none; }
.server-access[open] > summary svg { transform: rotate(90deg); }
fieldset { min-width: 0; border: 0; padding: 0 0 16px; margin: 0; display: grid; gap: 12px; }
label { display: grid; gap: 7px; font-size: 14px; }
input[type=text] { width: 100%; min-width: 0; box-sizing: border-box; color: var(--ink); background: var(--wash);
  border: 1px solid var(--line); padding: 11px; border-radius: 10px; font: inherit; }
p { font-size: 13px; color: var(--quiet); margin: 0 0 6px; line-height: 1.55; }
p.warn { color: var(--signal); }
.discovery { display: flex; justify-content: space-between; align-items: center; min-height: 40px; cursor: pointer; }
.discovery input { appearance: none; flex: none; width: 44px; height: 26px; padding: 3px; margin: 0; border: none; background: var(--quiet); border-radius: 18px; cursor: pointer; }
.discovery input:checked { background: var(--signal); }
.discovery input::after { content: ''; display: block; width: 20px; height: 20px; background: white; border-radius: 50%; }
.discovery input:checked::after { transform: translateX(18px); }
button { justify-self: end; padding: 10px 15px; border-radius: 14px; color: var(--paper); background: var(--ink); }
</style>
