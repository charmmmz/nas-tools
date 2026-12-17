<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import { computed, ref } from 'vue'
import { Globe, Server } from '@lucide/vue'
import SettingRow from './SettingRow.vue'
import SettingsSection from './SettingsSection.vue'
import { useSettingsRows } from './settingsRows'
import { addressSummary } from './settingsSummary'
import { request } from './api'

type Access = { name: string; domain: string; enabled: boolean; publishing: boolean; preferred: boolean }
const config = ref<Access>()
const pending = ref(false)
const message = ref('')
const failed = ref(false)
const { mobile, expanded } = useSettingsRows()
const saved = ref<Access>()
const changed = computed(() => JSON.stringify(config.value) !== JSON.stringify(saved.value))

async function update(save: boolean) {
  if (pending.value) return
  pending.value = true
  failed.value = false
  message.value = ''
  try {
    const data = config.value
    config.value = await request<Access>(
      'server-access',
      undefined,
      save && data
        ? { name: data.name.trim(), domain: data.domain.trim(), enabled: data.enabled }
        : undefined,
    )
    saved.value = { ...config.value }
    if (save) message.value = '已保存服务器访问设置'
  } catch (error) {
    failed.value = true
    message.value = (error as Error).message
  } finally {
    pending.value = false
  }
}
function toggle(show: boolean) {
  if (show && !changed.value) update(false)
  if (!show) expanded.value = ''
}
</script>

<template>
  <SettingsSection title="服务器访问" :mobile="mobile" @toggle="toggle">
    <form v-if="config" @submit.prevent="update(true)" @input="message = ''">
      <fieldset :disabled="pending">
        <SettingRow
          label="服务器名称"
          :icon="Server"
          :summary="config.name || '必填'"
          :changed="config.name !== saved?.name"
          :value="config.name"
          @restore="config.name = $event"
        >
          <label
            ><span v-if="!mobile">服务器名称</span
            ><input
              aria-label="服务器名称"
              v-model="config.name"
              type="text"
              required
              placeholder="Row 9"
              maxlength="63"
              autocomplete="off"
          /></label>
        </SettingRow>
        <SettingRow
          label="外网访问地址"
          :icon="Globe"
          :summary="config.domain ? addressSummary(config.domain) : '未设置'"
          :changed="config.domain !== saved?.domain"
          :value="config.domain"
          @restore="config.domain = $event"
        >
          <label
            ><span v-if="!mobile">外网访问地址</span
            ><input
              aria-label="外网访问地址"
              v-model="config.domain"
              placeholder="https://row9.example.com:8443"
              type="text"
              inputmode="url"
              autocapitalize="none"
              spellcheck="false"
              autocomplete="off"
          /></label>
          <p>与通知链接共用。请填写内外网均可访问的 HTTPS 地址。留空时，App 使用局域网地址。</p>
        </SettingRow>
        <label class="discovery"
          >允许局域网发现<input v-model="config.enabled" type="checkbox" role="switch"
        /></label>
        <p v-if="!mobile || changed">
          开启后，同一网络的设备可以发现服务器名称和连接地址。访问片库仍需登录。
        </p>
        <template v-if="config.enabled && !changed">
          <p v-if="!config.publishing" class="warn">尚未开始广播。请检查网络接口和服务日志，仍可手动连接。</p>
          <p v-else-if="config.domain && !config.preferred" class="warn">
            当前外网地址仅用于通知。请改为完整的 HTTPS 地址供 App 登录。
          </p>
          <p v-else>
            {{
              mobile
                ? '正在广播名称和地址，访问片库仍需登录。'
                : '正在通过 Bonjour 广播。若使用 Docker 桥接网络，手机可能收不到广播，仍可手动输入地址。'
            }}
          </p>
        </template>
        <button v-if="!mobile || (changed && !expanded)" type="submit">保存设置</button>
      </fieldset>
    </form>
    <p v-if="pending"><LoadingStatus label="正在更新设置" /></p>
    <p v-else-if="message" role="status" :class="{ warn: failed }">{{ message }}</p>
  </SettingsSection>
</template>

<style scoped>
fieldset {
  min-width: 0;
  border: 0;
  padding: 0 0 16px;
  margin: 0;
  display: grid;
  gap: 12px;
}
label {
  display: grid;
  gap: 7px;
  font-size: 14px;
}
input[type='text'] {
  width: 100%;
  min-width: 0;
  box-sizing: border-box;
  color: var(--ink);
  background: var(--wash);
  border: 1px solid var(--line);
  padding: 11px;
  border-radius: 10px;
  font: inherit;
}
p {
  font-size: 13px;
  color: var(--quiet);
  margin: 0 0 6px;
  line-height: 1.55;
}
p.warn {
  color: var(--signal);
}
.discovery {
  display: flex;
  justify-content: space-between;
  align-items: center;
  min-height: 40px;
  cursor: pointer;
}
.discovery input {
  appearance: none;
  flex: none;
  width: 44px;
  height: 26px;
  padding: 3px;
  margin: 0;
  border: none;
  background: var(--quiet);
  border-radius: 18px;
  cursor: pointer;
}
.discovery input:checked {
  background: var(--signal);
}
.discovery input::after {
  content: '';
  display: block;
  width: 20px;
  height: 20px;
  background: white;
  border-radius: 50%;
}
.discovery input:checked::after {
  transform: translateX(18px);
}
button {
  justify-self: end;
  padding: 10px 15px;
  border-radius: 14px;
  color: var(--paper);
  background: var(--ink);
}
@media (max-width: 760px) {
  fieldset {
    gap: 0;
  }
  .discovery {
    min-height: 62px;
    font-size: 16px;
  }
  .setting-row p {
    margin-top: 8px;
  }
  button {
    min-height: 44px;
    border-radius: 24px;
    margin-top: 10px;
  }
}
</style>
