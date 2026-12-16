<script setup lang="ts">
import { Bell, Search } from '@lucide/vue'
import { allowed, type Film } from './api'
import FilmFavorite from './FilmFavorite.vue'

defineProps<{
  film: Film
  canSearch: boolean
  canFollow: boolean
  subscribed: boolean
  busy: boolean
  episode?: boolean
  subscriptionError?: boolean
}>()
defineEmits<{ find: []; subscribe: [] }>()
</script>

<template>
  <div class="film-actions" role="group" aria-label="影片操作">
    <button
      v-if="canSearch"
      type="button"
      class="film-find"
      :disabled="busy"
      :title="episode ? '查找本集' : film.type === 'TV' ? '查找本季' : '查找版本'"
      @click="$emit('find')"
    >
      <span><Search aria-hidden="true" />{{ busy ? '提交中…' : episode ? '查找本集' : '查找资源' }}</span>
    </button>
    <button
      v-if="canFollow"
      type="button"
      class="film-bell"
      :class="{ subscribed }"
      :title="subscribed ? '管理订阅' : subscriptionError ? '核对订阅状态' : film.type === 'TV' ? '订阅本季' : '添加订阅'"
      :aria-label="subscribed ? '管理订阅' : subscriptionError ? '核对订阅状态' : '添加订阅'"
      :aria-pressed="subscriptionError && !subscribed ? undefined : subscribed"
      @click="$emit('subscribe')"
    >
      <Bell aria-hidden="true" :fill="subscribed ? 'currentColor' : 'none'" />
      {{ subscribed ? '已订阅' : subscriptionError ? '待核对' : '订阅' }}
    </button>
    <FilmFavorite v-if="allowed('探索')" :film="film" />
  </div>
</template>

<style>
.film-actions {
  --action-ink: var(--ink);
  --action-muted: var(--quiet);
  --action-tint: var(--wash);
  --heart-fill: light-dark(#955f51, #d09b88);
  --heart-border: var(--line);
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0 16px;
}
:where(:root[data-preset='0']) .film-actions {
  --action-muted: light-dark(#65645d, #b3b2aa);
  --heart-border: light-dark(#deddd4, #3c3c37);
}
.film-actions:not(:has(button)) {
  display: none;
}
.film-actions > button {
  color: var(--action-muted);
  flex: none;
  min-height: 46px;
  min-width: 44px;
  gap: 7px;
  border-radius: 24px;
  font-size: 14px;
  font-weight: 500;
  line-height: 1.2;
}
.film-actions > button svg {
  width: 17px;
  height: 17px;
  stroke-width: 1.85;
}
.film-actions .film-find span,
.film-actions .fd-favorite span {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 36px;
  border-radius: 24px;
  transition: background-color 160ms;
}
.film-actions .film-find span {
  padding-inline: 15px;
  background: var(--action-tint);
  color: var(--action-ink);
}
.film-actions .film-bell.subscribed {
  color: var(--action-ink);
}
.film-actions .fd-favorite {
  margin-inline-start: auto;
  width: 46px;
}
.film-actions .fd-favorite span {
  width: 36px;
  border: 1px solid var(--heart-border);
}
.film-actions .fd-favorite svg {
  width: 18px;
  height: 18px;
}
.film-actions .fd-favorite[aria-pressed='true'] span {
  color: var(--heart-fill);
}
.film-actions .fd-warning {
  flex-basis: 100%;
  font-size: 13px;
  color: var(--action-ink);
}
@container (max-width: 350px) {
  .film-actions {
    column-gap: 10px;
  }
  .film-actions .film-find span {
    padding-inline: 10px;
  }
}
@media (hover: hover) {
  .film-actions > button:not(:disabled):hover {
    color: var(--action-ink);
  }
  .film-actions .film-find:not(:disabled):hover span {
    background: color-mix(in srgb, var(--action-ink) 6%, var(--action-tint));
  }
  .film-actions .fd-favorite:not(:disabled):hover span {
    background: var(--action-tint);
  }
}
</style>
