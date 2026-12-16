<script setup lang="ts">
import InlineReveal from './InlineReveal.vue'
import { computed, ref, watch } from 'vue'
import { Captions, CircleCheck, Circle, ChevronDown, Search, Play } from '@lucide/vue'
import { allowed, playLink, serverName, type Film } from './api'
import type { Holdings } from './filmDetail'
import { taskLabel } from './filmStatus'
import type { Download } from './api'
import AudioTracks from './AudioTracks.vue'
import DownloadRing from './DownloadRing.vue'

const props = defineProps<{
  film: Film
  stock?: Holdings
  initialFile?: string
  season: number
  episode: number
  episodes: number[]
  task?: Download
  canSearch: boolean
  busy: boolean
}>()
const emit = defineEmits<{ select: [n: number]; find: []; tasks: [] }>()
const tv = computed(() => props.film.type === 'TV')
const versions = computed(() =>
  tv.value ? props.stock?.episodes[props.episode] || [] : props.stock?.versions || [],
)
const pick = ref(props.initialFile ? Math.max(0, versions.value.findIndex(v => v.file_key === props.initialFile)) : 0)
const showSubs = ref(false)
function chooseVersion(index: number) {
  pick.value = index
  showSubs.value = false
}
const current = computed(() => versions.value[pick.value] || versions.value[0])
watch(
  () => [props.episode, props.season, props.stock],
  () => {
    pick.value = 0
    showSubs.value = false
  },
)
</script>
<template>
  <section aria-label="版本与文件">
    <div class="fd-spread">
      <label v-if="tv && episodes.length" class="fd-select">
        S{{ season }} · 第 {{ episode }} 集 <ChevronDown />
        <select
          aria-label="选择集数"
          :value="episode"
          @change="emit('select', Number(($event.target as HTMLSelectElement).value))"
        >
          <option v-for="n in episodes" :key="n" :value="n">第 {{ n }} 集</option>
        </select>
      </label>
      <small v-else>{{
        [stock ? serverName(film) : '', versions.length ? versions.length + ' 个版本' : '']
          .filter(Boolean)
          .join(' · ')
      }}</small>
      <button v-if="canSearch" class="fd-link" :disabled="busy" @click="emit('find')">
        <Search />{{ tv && episode ? '查找本集' : '查找版本' }}
      </button>
    </div>
    <template v-if="current">
      <button
        v-for="(version, index) of versions"
        :key="index"
        class="fd-row"
        :aria-pressed="current === version"
        @click="chooseVersion(index)"
      >
        <CircleCheck v-if="current === version" class="fd-green" /><Circle v-else />
        <span
          ><strong>{{ version.resolution || '画质未知' }}</strong
          ><small>{{
            [version.codec, version.range, version.size].filter(Boolean).join(' · ') || version.file
          }}</small></span
        >
        <small v-if="versions.length > 1">版本 {{ index + 1 }}</small>
      </button>
      <dl class="fd-data">
        <template v-if="current.video_detail">
          <dt>视频</dt>
          <dd>{{ current.video_detail }}</dd>
        </template>
        <dt>音轨</dt>
        <dd><AudioTracks :version="current" /></dd>
        <template v-if="current.inferred?.length">
          <dt>推断</dt>
          <dd>{{ current.inference_note }}</dd>
        </template>
        <dt>字幕</dt>
        <dd>
          <button
            v-if="current.subtitles?.length"
            class="fd-link inline-toggle"
            :aria-expanded="showSubs"
            @click="showSubs = !showSubs"
          >
            <Captions />{{ current.subtitles.length }} 条字幕 <ChevronDown />
          </button>
          <template v-else>{{ current.subtitles === null ? '暂无信息' : '未发现字幕' }}</template>
          <InlineReveal :open="showSubs">
            <div v-for="(track, index) of current.subtitles" :key="index">
              {{ track.label }} · {{ track.external ? '外挂' : '内嵌' }}
            </div>
          </InlineReveal>
        </dd>
        <dt>文件</dt>
        <dd class="fd-path">{{ current.file || '未提供文件名' }}</dd>
        <template v-if="current.folder && allowed('媒体整理')"
          ><dt>位置</dt>
          <dd class="fd-path">{{ current.folder }}</dd></template
        >
      </dl>
      <a
        v-if="playLink({ ...film, media_server_url: current.url })"
        :href="current.url"
        target="_blank"
        rel="noopener noreferrer"
        class="fd-link"
        ><Play />在 {{ serverName(film) }} 中打开条目</a
      >
    </template>
    <div v-else-if="task" class="fd-row">
      <DownloadRing :task="task" /><span>{{ taskLabel(task) }}</span
      ><button @click="emit('tasks')" class="fd-link">查看任务</button>
    </div>
    <p v-else class="fd-muted">
      {{
        stock?.local === false
          ? '同步片库暂无匹配条目'
          : tv && stock?.complete && episode
            ? '本集尚未入库'
            : '暂无可核对的文件信息'
      }}
    </p>
  </section>
</template>
