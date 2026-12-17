<script setup lang="ts">
import LoadingStatus from './LoadingStatus.vue'
import { computed, ref, watch, onUnmounted } from 'vue'
import { ChevronRight, SlidersHorizontal, Languages, Copy, FileSearch } from '@lucide/vue'
import SettingRow from './SettingRow.vue'
import { useSettingsRows } from './settingsRows'
import { request } from './api'
import { languages, duplicates, defaults, languageMatches, type SubtitleDefaults } from './subtitleChoices'
import { path, useSubtitlePreferences } from './useSubtitlePreferences'
import ResourceModal from './ResourceModal.vue'

const props = defineProps<{ video?: string; profile?: boolean }>()
const { mobile, expanded } = useSettingsRows()
const compact = computed(() => mobile.value && props.profile)
const { preferences, error, retry, save } = useSubtitlePreferences()
const open = ref(false),
  saving = ref(false),
  checking = ref(false)
const draft = ref<SubtitleDefaults>({ ...defaults })
const changed = computed(
  () =>
    draft.value.language !== preferences.value?.language ||
    draft.value.duplicate !== preferences.value?.duplicate,
)
watch(
  draft,
  () => {
    notice.value = ''
  },
  { deep: true },
)
const notice = ref(''),
  failure = ref('')
const video = ref(''),
  subtitle = ref('')
const sample = ref<{
  video: string
  subtitle: string
  video_rate: string
  subtitle_rate: string
  language: string
  format: string
  source_ok: boolean
  episode_ok: boolean
}>()
let probe: AbortController | undefined
const summary = computed(() =>
  preferences.value
    ? [languages[preferences.value.language], duplicates[preferences.value.duplicate]].join(' · ')
    : '',
)
const rateConflict = computed(
  () =>
    sample.value?.video_rate &&
    sample.value.subtitle_rate &&
    sample.value.video_rate !== sample.value.subtitle_rate,
)
function close() {
  if (saving.value) return
  probe?.abort()
  open.value = false
}
function edit() {
  draft.value = { ...(preferences.value || defaults) }
  notice.value = failure.value = ''
  sample.value = undefined
  video.value = props.video || 'Sample.2025.2160p.WEB-DL.23.976fps.mkv'
  subtitle.value = video.value.replace(/\.[^.]*$/, '') + '.zh-CN.srt'
  open.value = true
}
async function commit() {
  if (saving.value) return
  saving.value = true
  failure.value = ''
  try {
    await save(draft.value)
    notice.value = '已保存，下次搜索生效'
    if (!props.profile) open.value = false
  } catch (e) {
    failure.value = (e as Error).message
  } finally {
    saving.value = false
  }
}
async function preview() {
  probe?.abort()
  const controller = new AbortController()
  probe = controller
  checking.value = true
  failure.value = ''
  try {
    const result = await request<typeof sample.value>(path + '/match', controller.signal, {
      video: video.value,
      subtitle: subtitle.value,
    })
    if (!controller.signal.aborted) sample.value = result
  } catch (e) {
    if (!controller.signal.aborted) failure.value = (e as Error).message
  } finally {
    if (probe === controller) checking.value = false
  }
}
watch([video, subtitle], () => {
  probe?.abort()
  sample.value = undefined
  failure.value = ''
})
watch(
  preferences,
  (value) => {
    if (props.profile && value && !open.value) edit()
  },
  { immediate: true },
)
onUnmounted(() => probe?.abort())
</script>
<template>
  <button v-if="error && !preferences" class="link cc-pref-trigger" @click="retry()">重新读取字幕偏好</button>
  <p v-else-if="profile && !preferences"><LoadingStatus label="正在读取字幕偏好" /></p>
  <button v-else-if="!profile" class="link cc-pref-trigger" :disabled="!preferences" @click="edit">
    <SlidersHorizontal />字幕偏好<small>{{ summary }}</small
    ><ChevronRight />
  </button>
  <small v-if="notice" role="status">{{ notice }}</small>
  <component
    :is="profile ? 'section' : ResourceModal"
    v-if="open"
    :title="profile ? undefined : '字幕偏好'"
    @close="close"
  >
    <div class="cc-pref" :class="{ inline: profile }">
      <p>仅用于当前账号的手动字幕搜索。共享服务与凭据不变。</p>
      <SettingRow
        :plain="!profile"
        label="首选语言"
        :icon="Languages"
        :summary="languages[draft.language]"
        :disabled="saving"
        :changed="preferences?.language !== draft.language"
        :value="draft.language"
        @restore="draft.language = $event"
      >
        <label
          ><span v-if="!compact">首选语言</span
          ><select aria-label="首选语言" v-model="draft.language" :disabled="saving">
            <option v-for="(label, key) of languages" :key="key" :value="key">{{ label }}</option>
          </select></label
        >
      </SettingRow>
      <SettingRow
        :plain="!profile"
        label="重名处理"
        :icon="Copy"
        :summary="duplicates[draft.duplicate]"
        :disabled="saving"
        :changed="preferences?.duplicate !== draft.duplicate"
        :value="draft.duplicate"
        @restore="draft.duplicate = $event"
      >
        <label
          ><span v-if="!compact">重名处理</span
          ><select aria-label="重名处理" v-model="draft.duplicate" :disabled="saving">
            <option v-for="(label, key) of duplicates" :key="key" :value="key">{{ label }}</option>
          </select></label
        >
        <p>替换已有外挂字幕时，每次都需单独确认。</p>
      </SettingRow>
      <SettingRow :plain="!profile" name="preview" label="字幕匹配预览" :icon="FileSearch">
        <h3 v-if="!compact">字幕匹配预览</h3>
        <p>只对照文件名，不读取文件或连接字幕服务。</p>
        <label>视频文件名<input v-model.trim="video" maxlength="250" autocomplete="off" /></label>
        <label>字幕文件名<input v-model.trim="subtitle" maxlength="250" autocomplete="off" /></label>
        <button class="alternate" :disabled="checking || saving || !video || !subtitle" @click="preview">
          {{ checking ? '核对中…' : '试匹配' }}
        </button>
        <div v-if="sample" class="cc-sample" role="status">
          <strong>{{
            !sample.episode_ok
              ? '分集不符或缺少集号'
              : rateConflict
                ? '帧率不同'
                : sample.source_ok
                  ? '片源与分辨率相符'
                  : '片源或分辨率待核对'
          }}</strong>
          <p>视频　{{ sample.video || '未标注' }} · {{ sample.video_rate || '帧率未知' }}</p>
          <p>字幕　{{ sample.subtitle || '未标注' }} · {{ sample.subtitle_rate || '帧率未知' }}</p>
          <p>
            {{ [sample.language, sample.format].filter(Boolean).join(' · ') }} ·
            {{ languageMatches(sample.language, draft.language) ? '符合语言筛选' : '不符合语言筛选' }}
          </p>
          <small>仅供选片参考，无法据此确认字幕时间轴。</small>
        </div>
      </SettingRow>
      <p v-if="failure" role="alert">{{ failure }}</p>
      <div class="cc-pref-actions" v-if="!compact || (changed && !expanded)">
        <button class="link" :disabled="saving" @click="profile ? edit() : close()">
          {{ profile ? '重置' : '取消' }}
        </button>
        <button class="primary" :disabled="saving" @click="commit">
          {{ saving ? '保存中…' : '保存偏好' }}
        </button>
      </div>
    </div>
  </component>
</template>
<style scoped>
.cc-pref-trigger {
  width: 100%;
  min-height: 44px;
  justify-content: flex-start;
  font-size: 14px;
  gap: 8px;
}
.cc-pref-trigger small {
  margin-left: auto;
  font-size: 12px;
  overflow-wrap: anywhere;
}
.cc-pref-trigger small + svg {
  margin-left: 0;
}
.cc-pref {
  width: min(420px, 100%);
  overflow-wrap: anywhere;
}
.cc-pref.inline {
  width: 100%;
}
.cc-pref.inline label {
  border-bottom: 1px solid var(--line);
  min-height: 56px;
  margin: 0;
  padding-block: 8px;
  font-size: 16px;
}
.cc-pref.inline h3 {
  font: bold 21px var(--serif);
  margin-top: 28px;
}
.cc-pref.inline .setting-row label:has(select) {
  border: none;
  padding: 0;
  min-height: 44px;
}
.cc-pref label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 12px 0;
  font-size: 14px;
}
.cc-pref input,
.cc-pref select {
  background: var(--wash);
  border-radius: 10px;
  color: var(--ink);
  padding: 10px;
  border: 0;
  min-height: 42px;
  font-size: 14px;
}
.cc-pref input {
  min-width: 0;
  flex: 1;
}
.cc-pref select {
  font-family: inherit;
  min-width: 45%;
}
.cc-pref h3 {
  font-size: 16px;
  font-weight: 600;
  line-height: 1.4;
  font-family: inherit;
  margin: 18px 0 6px;
}
.cc-pref p {
  font-size: 13px;
  line-height: 1.65;
  color: var(--quiet);
  margin: 6px 0;
}
.cc-pref [role='alert'] {
  color: var(--signal);
}
.cc-pref-actions {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 22px;
  margin-top: 18px;
}
.cc-sample {
  padding: 12px 14px;
  background: var(--wash);
  border-radius: 12px;
  margin-top: 12px;
}
@media (max-width: 540px) {
  .cc-pref label:has(input) {
    display: grid;
    gap: 5px;
    grid-template-columns: minmax(0, 1fr);
  }
  .cc-pref input,
  .cc-pref select {
    font-size: 16px;
  }
  .cc-pref input {
    width: 100%;
  }
}
</style>
