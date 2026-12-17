<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import { ref } from 'vue'
import { useQueryClient } from '@tanstack/vue-query'
import { ChevronRight } from '@lucide/vue'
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
const config = ref<Settings>()
const key = ref('')
const pending = ref(false)
const message = ref('')
const failed = ref(false)
const client = useQueryClient()
const path = 'library/search-settings'
async function update(action: 'load' | 'test' | 'save') {
  if (pending.value) return
  pending.value = true
  failed.value = false
  message.value = ''
  try {
    if (action === 'load') {
      config.value = await request<Settings>(path)
    } else if (config.value) {
      const { has_key, ...settings } = config.value
      const body = { action, settings: { ...settings, key: key.value } }
      if (action === 'test') {
        const data = await request<{ total: number }>(path, undefined, body)
        message.value = '连接正常，索引内有 ' + data.total + ' 条电影和剧集记录'
      } else {
        config.value = await request<Settings>(path, undefined, body)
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
function toggle(e: Event) {
  if ((e.target as HTMLDetailsElement).open) update('load')
  else key.value = ''
}
</script>

<template>
  <details class="engine" @toggle="toggle">
    <summary class="spec">片库搜索引擎<ChevronRight /></summary>
    <form v-if="config" @submit.prevent="update('save')" @input="message = ''">
      <fieldset :disabled="pending">
        <p>所有账号的 Web 和 iOS 共用。在线搜索仍使用 TMDB 或豆瓣。</p>
        <label
          >搜索引擎
          <select v-model="config.engine">
            <option value="local">本地搜索</option>
            <option value="meilisearch">Meilisearch · Jellyfin</option>
          </select>
        </label>
        <template v-if="config.engine === 'meilisearch'">
          <label
            >服务地址<input
              v-model.trim="config.url"
              type="url"
              required
              placeholder="http://meilisearch:7700"
          /></label>
          <label>索引名称<input v-model.trim="config.index" required /></label>
          <label
            >搜索密钥<input
              v-model="key"
              type="password"
              autocomplete="off"
              :placeholder="config.has_key ? '已设置，地址和索引不变时可留空' : '仅授予此索引的搜索权限'"
          /></label>
          <label
            >匹配策略
            <select v-model="config.strategy">
              <option value="all">严格匹配 · 所有词</option>
              <option value="last">宽松匹配</option>
              <option value="frequency">词频优先</option>
            </select>
          </label>
          <label
            >搜索范围
            <select v-model="config.scope">
              <option value="titles">片名及多语言别名</option>
              <option value="metadata">片名及元数据</option>
              <option value="full">全文搜索</option>
            </select>
          </label>
          <p v-if="config.scope === 'full'">仅拥有媒体整理权限的账号会匹配目录和文件路径。</p>
          <label class="check"
            ><input v-model="config.fallback" type="checkbox" />服务异常时使用本地搜索</label
          >
          <details>
            <summary>高级设置</summary>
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
          </details>
        </template>
        <label class="check"><input v-model="config.years" type="checkbox" />识别片名后的上映年份</label>
        <div class="controls">
          <button v-if="config.engine === 'meilisearch'" type="button" @click="update('test')">
            测试连接
          </button>
          <button type="submit">保存设置</button>
        </div>
      </fieldset>
    </form>
    <p v-if="pending"><LoadingStatus label="正在更新设置" /></p>
    <p v-else-if="message" role="status" :class="{ failed }">{{ message }}</p>
  </details>
</template>

<style scoped>
.engine {
  border-bottom: 1px solid var(--line);
}
summary {
  cursor: pointer;
  list-style: none;
}
summary::-webkit-details-marker {
  display: none;
}
.engine[open] > summary svg {
  transform: rotate(90deg);
}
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
</style>
