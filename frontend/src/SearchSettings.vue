<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import { computed, ref } from 'vue'
import { useQueryClient } from '@tanstack/vue-query'
import { Globe, KeyRound, Database, Search, Settings2, ListChecks } from '@lucide/vue'
import { addressSummary } from './settingsSummary'
import SettingRow from './SettingRow.vue'
import SettingsSection from './SettingsSection.vue'
import { useSettingsRows } from './settingsRows'
import { request } from './api'

type Settings = {
  engine: 'meilisearch' | 'local'
  url: string
  index: string
  strategy: 'all' | 'last' | 'frequency'
  scope: 'titles' | 'metadata' | 'full'
  fallback: boolean
  years: boolean
  timeout: number
  score: number
  cache: number
  has_key: boolean
}
const { mobile, expanded } = useSettingsRows()
const engines = { local: '本地搜索', meilisearch: 'Meilisearch · Jellyfin' }
const strategies = { all: '严格匹配 · 所有词', last: '宽松匹配', frequency: '词频优先' }
const scopes = { titles: '片名及多语言别名', metadata: '片名及元数据', full: '全文搜索' }
const saved = ref<Settings>()
const config = ref<Settings>()
const key = ref('')
const pending = ref(false)
const changed = computed(() => !!key.value || JSON.stringify(config.value) !== JSON.stringify(saved.value))
const missing = computed(() => {
  if (config.value?.engine !== 'meilisearch') return ''
  if (!config.value.url) return 'url'
  if (!config.value.index) return 'index'
  return ''
})
const message = ref('')
const failed = ref(false)
const client = useQueryClient()
const path = 'library/search-settings'
async function update(action: 'load' | 'test' | 'save') {
  if (pending.value) return
  if (mobile.value && action !== 'load' && missing.value) {
    expanded.value = missing.value
    failed.value = true
    message.value = missing.value === 'url' ? '请填写服务地址。' : '请填写索引名称。'
    return
  }
  pending.value = true
  failed.value = false
  message.value = ''
  try {
    if (action === 'load') {
      config.value = await request<Settings>(path)
      saved.value = { ...config.value }
    } else if (config.value) {
      const { has_key, ...settings } = config.value
      const body = {
        action,
        settings: { ...settings, key: settings.engine === 'meilisearch' ? key.value : '' },
      }
      if (action === 'test') {
        const data = await request<{ total: number }>(path, undefined, body)
        message.value = '连接正常，索引内有 ' + data.total + ' 条电影和剧集记录'
      } else {
        config.value = await request<Settings>(path, undefined, body)
        saved.value = { ...config.value }
        key.value = ''
        message.value = '已保存，所有账号共用此配置'
        client.invalidateQueries({ queryKey: ['library', 'matches'] })
      }
    }
  } catch (e) {
    failed.value = true
    message.value = (e as Error).message
  } finally {
    pending.value = false
  }
}
function toggle(show: boolean) {
  if (show && !changed.value) update('load')
  if (!show) {
    key.value = ''
    expanded.value = ''
  }
}
</script>

<template>
  <SettingsSection title="片库搜索引擎" :mobile="mobile" @toggle="toggle">
    <form class="engine" v-if="config" @submit.prevent="update('save')" @input="message = ''">
      <fieldset :disabled="pending">
        <p>所有账号的 Web 和 iOS 共用。在线搜索仍使用 TMDB 或豆瓣。</p>
        <SettingRow
          label="搜索引擎"
          :icon="Search"
          :summary="engines[config.engine]"
          :changed="config.engine !== saved?.engine"
          :value="config.engine"
          @restore="config.engine = $event"
        >
          <label
            ><span v-if="!mobile">搜索引擎</span
            ><select v-model="config.engine" aria-label="搜索引擎">
              <option v-for="(title, id) in engines" :key="id" :value="id">{{ title }}</option>
            </select></label
          >
        </SettingRow>
        <template v-if="config.engine === 'meilisearch'">
          <SettingRow
            name="url"
            label="服务地址"
            :icon="Globe"
            :summary="addressSummary(config.url)"
            :changed="config.url !== saved?.url"
            :value="config.url"
            @restore="config.url = $event"
          >
            <label
              ><span v-if="!mobile">服务地址</span
              ><input
                aria-label="服务地址"
                v-model.trim="config.url"
                type="url"
                required
                placeholder="http://meilisearch:7700"
            /></label>
          </SettingRow>
          <SettingRow
            name="index"
            label="索引名称"
            :icon="Database"
            :summary="config.index || '必填'"
            :changed="config.index !== saved?.index"
            :value="config.index"
            @restore="config.index = $event"
          >
            <label
              ><span v-if="!mobile">索引名称</span
              ><input aria-label="索引名称" v-model.trim="config.index" required
            /></label>
          </SettingRow>
          <SettingRow
            label="搜索密钥"
            :icon="KeyRound"
            :summary="key ? '待保存' : config.has_key ? '已配置' : '未配置'"
            :changed="!!key"
            :value="key"
            @restore="key = $event"
          >
            <label
              ><span v-if="!mobile">搜索密钥</span
              ><input
                aria-label="搜索密钥"
                v-model="key"
                type="password"
                autocomplete="off"
                :placeholder="config.has_key ? '已设置，地址和索引不变时可留空' : '仅授予此索引的搜索权限'"
            /></label>
          </SettingRow>
          <SettingRow
            label="匹配策略"
            :icon="Settings2"
            :summary="strategies[config.strategy]"
            :changed="config.strategy !== saved?.strategy"
            :value="config.strategy"
            @restore="config.strategy = $event"
          >
            <label
              ><span v-if="!mobile">匹配策略</span
              ><select v-model="config.strategy" aria-label="匹配策略">
                <option v-for="(title, id) in strategies" :key="id" :value="id">{{ title }}</option>
              </select></label
            >
          </SettingRow>
          <SettingRow
            label="搜索范围"
            :icon="ListChecks"
            :summary="scopes[config.scope]"
            :changed="config.scope !== saved?.scope"
            :value="config.scope"
            @restore="config.scope = $event"
          >
            <label
              ><span v-if="!mobile">搜索范围</span
              ><select v-model="config.scope" aria-label="搜索范围">
                <option v-for="(title, id) in scopes" :key="id" :value="id">{{ title }}</option>
              </select></label
            >
          </SettingRow>
          <p v-if="config.scope === 'full'">仅拥有媒体整理权限的账号会匹配目录和文件路径。</p>
          <label class="check"
            ><input v-model="config.fallback" role="switch" type="checkbox" />服务异常时使用本地搜索</label
          >
          <SettingRow label="高级设置" :icon="Settings2" :summary="config.timeout + ' 秒超时'">
            <component :is="mobile ? 'div' : 'details'">
              <summary v-if="!mobile">高级设置</summary>
              <label
                >最低相关性分数（0–99）<input
                  type="number"
                  min="0"
                  max="99"
                  required
                  v-model.number="config.score"
              /></label>
              <label
                >超时（秒）<input
                  type="number"
                  min="0.2"
                  max="10"
                  step="0.1"
                  required
                  v-model.number="config.timeout"
              /></label>
              <label
                >缓存（秒）<input type="number" min="0" max="300" required v-model.number="config.cache"
              /></label>
            </component>
          </SettingRow>
        </template>
        <label class="check"
          ><input v-model="config.years" role="switch" type="checkbox" />识别片名后的上映年份</label
        >
        <div v-if="!mobile || !expanded" class="controls">
          <button v-if="config.engine === 'meilisearch'" type="button" @click="update('test')">
            测试连接
          </button>
          <button v-if="!mobile || changed" type="submit">保存设置</button>
        </div>
      </fieldset>
    </form>
    <p v-if="pending"><LoadingStatus label="正在更新设置" /></p>
    <p v-else-if="message" role="status" :class="{ failed }">{{ message }}</p>
  </SettingsSection>
</template>

<style scoped>
.engine fieldset {
  border: 0;
  padding: 0 0 15px;
  margin: 0;
  min-width: 0;
  display: grid;
  gap: 13px;
}
.engine p {
  font-size: 13px;
  color: var(--quiet);
  margin: 4px 0 9px;
}
.engine label {
  display: grid;
  gap: 6px;
  margin: 0;
  font-size: 14px;
}
.engine input:not([type='checkbox']),
.engine select {
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
  border-radius: 9px;
  padding: 10px;
  color: var(--ink);
  background: var(--wash);
  border: 1px solid var(--line);
  font: inherit;
}
.engine details label {
  margin-top: 10px;
}
.engine label.check,
.controls {
  display: flex;
  align-items: center;
  gap: 9px;
}
.engine input[type='checkbox'] {
  appearance: auto;
  width: 17px;
  height: 17px;
  accent-color: var(--signal);
}
.controls {
  justify-content: flex-end;
}
.controls button {
  padding: 9px 13px;
  border-radius: 12px;
  background: var(--wash);
}
.controls button[type='submit'] {
  color: var(--paper);
  background: var(--ink);
}
.engine .failed {
  color: var(--signal);
}
@media (max-width: 760px) {
  .engine fieldset {
    gap: 0;
  }
  .engine label.check {
    min-height: 62px;
    font-size: 16px;
    justify-content: space-between;
    border-bottom: 1px solid var(--line);
  }
  .engine .check input {
    order: 1;
  }
  .engine .setting-row label + label {
    margin-top: 12px;
  }
  .controls:not(:empty) {
    margin-top: 18px;
  }
  .controls button {
    border-radius: 24px;
    min-height: 44px;
  }
}
</style>
