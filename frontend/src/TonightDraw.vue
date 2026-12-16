<script setup lang="ts">
import { computed, nextTick, reactive, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { ArrowUpRight, Dice5, RotateCcw } from '@lucide/vue'
import { facts, playLink, request, serverName, title, type Discovery, type Film } from './api'
import { drawThree, genres, lengths, moods, tonightDeck, type DrawPreferences } from './tonight'
import Poster from './Poster.vue'
import ResourceModal from './ResourceModal.vue'

const emit = defineEmits<{ close: []; details: [film: Film] }>()
const { data, isFetching, error, refetch } = useQuery({
  queryKey: ['discover'],
  queryFn: ({ signal }) => request<Discovery>('discover', signal),
})
const deck = computed(() => tonightDeck(data.value?.sections ?? []))
const preferences = reactive<DrawPreferences>({ duration: '不限', genre: '不限', mood: '随缘' })
const filters = [
  { key: 'duration', label: '片长', options: lengths },
  { key: 'genre', label: '类型', options: Object.keys(genres) },
  { key: 'mood', label: '心情', options: Object.keys(moods) },
] as const
const hand = ref<Film[]>([])
const round = ref(0)
const pick = ref<Film>()
const message = ref('')
const heading = ref<HTMLElement>()
const letters = ['A', 'B', 'C']

function focusStage() {
  nextTick(() => heading.value?.focus())
}
function deal() {
  hand.value = drawThree(deck.value, preferences)
  message.value = hand.value.length ? '' : '符合这个类型的影片不足三部，换个类型试试。'
  if (hand.value.length) {
    round.value++
    focusStage()
  }
}
function reveal(film: Film) {
  pick.value = film
  focusStage()
}
function reset() {
  hand.value = []
  pick.value = undefined
  message.value = ''
  focusStage()
}
</script>

<template>
  <ResourceModal title="今晚看什么" @close="emit('close')">
    <div class="tonight">
      <template v-if="!hand.length && deck.length < 3">
        <p v-if="isFetching" role="status">正在准备今晚的卡组…</p>
        <template v-else>
          <p role="status">{{ error ? '馆内推荐加载失败。' : '馆内推荐中可抽取的影片不足三部。' }}</p>
          <button class="alternate" @click="refetch()">重新加载馆内推荐</button>
        </template>
      </template>
      <template v-else-if="!hand.length">
        <p ref="heading" tabindex="-1">类型按所选条件匹配，片长和心情相符的影片优先。</p>
        <fieldset v-for="filter in filters" :key="filter.key">
          <legend>{{ filter.label }}</legend>
          <div class="choices">
            <label v-for="option in filter.options" :key="option">
              <input
                v-model="preferences[filter.key]"
                type="radio"
                :name="filter.key"
                :value="option"
                @change="message = ''"
              />
              <span>{{ option }}</span>
            </label>
          </div>
        </fieldset>
        <p v-if="message" role="alert">{{ message }}</p>
        <button class="primary" @click="deal"><Dice5 />洗牌，给我三张</button>
      </template>
      <template v-else-if="!pick">
        <h3 ref="heading" tabindex="-1">选一张，揭晓今晚的电影</h3>
        <div class="hand" :key="round">
          <button
            v-for="(film, index) in hand"
            :key="film.key"
            :aria-label="'未知电影卡 ' + letters[index]"
            @click="reveal(film)"
          >
            <img :src="'/static/img/row9/horizon-dark.webp'" alt="" />
            <span>Row <i>9</i></span
            ><b>{{ letters[index] }}</b>
          </button>
        </div>
        <div class="foot">
          <button class="link" @click="reset">调整偏好</button>
          <button class="alternate" @click="deal"><RotateCcw />重新洗牌</button>
        </div>
      </template>
      <template v-else>
        <div class="reveal" :key="pick.key">
          <div class="cover"><Poster :src="pick.image" /></div>
          <h3 ref="heading" tabindex="-1">{{ title(pick) }}</h3>
          <p>{{ facts(pick).join(' · ') }}</p>
        </div>
        <a
          v-if="playLink(pick)"
          class="primary"
          :href="playLink(pick)"
          target="_blank"
          rel="noopener noreferrer"
        >
          在 {{ serverName(pick) }} 中打开 <ArrowUpRight />
        </a>
        <div class="foot">
          <button class="link" @click="reset"><RotateCcw />重新抽取</button>
          <button class="alternate" @click="emit('details', pick)">影片详情 <ArrowUpRight /></button>
        </div>
      </template>
    </div>
  </ResourceModal>
</template>

<style scoped>
.tonight {
  display: grid;
  gap: 22px;
  padding-bottom: 6px;
}
.tonight p {
  color: var(--quiet);
  line-height: 1.6;
}
.tonight [role='alert'] {
  color: var(--signal);
}
.tonight :is(h3, legend) {
  font: 650 20px/1.35 var(--serif);
}
fieldset,
legend {
  margin: 0;
  border: 0;
  padding: 0;
  min-width: 0;
}
.choices,
.foot {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.choices {
  margin-top: 10px;
}
.choices label {
  position: relative;
  cursor: pointer;
}
.choices input {
  position: absolute;
  width: 100%;
  height: 100%;
  inset: 0;
  margin: 0;
  opacity: 0;
  cursor: pointer;
}
.choices span {
  display: block;
  padding: 9px 15px;
  border-radius: 30px;
  background: var(--wash);
}
.choices input:checked + span {
  background: var(--ink);
  color: var(--paper);
}
.choices input:focus-visible + span {
  outline: 2px solid var(--signal);
  outline-offset: 2px;
}
.foot {
  justify-content: space-between;
}
.hand {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: clamp(8px, 3vw, 16px);
}
.hand button {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  display: flex;
  aspect-ratio: 2/3;
  flex-direction: column;
  justify-content: space-between;
  padding: 12% 0;
  background: #171816;
  border-radius: 10px;
  color: #f8f7f2;
  font: 700 clamp(16px, 4vw, 24px) / 1 var(--latin);
  box-shadow: inset 0 0 0 1px #ffffff24;
  transition: transform 0.2s var(--ease);
}
.hand img {
  position: absolute;
  inset: auto 0 0;
  width: 100%;
  height: 88%;
  z-index: -1;
  object-fit: cover;
  object-position: 54% center;
  mask-image: linear-gradient(transparent, #000 18%, #000 82%, #0007);
}
.hand i {
  color: #ff906a;
}
.hand b {
  font-size: 17px;
}
@media (hover: hover) {
  .hand button:hover {
    transform: translateY(-4px);
  }
}
@media (prefers-reduced-motion: no-preference) {
  .hand button {
    animation: deal 0.24s var(--ease) backwards;
  }
  .hand button:nth-child(2) {
    animation-delay: 45ms;
  }
  .hand button:nth-child(3) {
    animation-delay: 90ms;
  }
}
@keyframes deal {
  from {
    opacity: 0;
    transform: translateY(9px) rotate(-3deg);
  }
}
.reveal {
  display: grid;
  justify-items: center;
  text-align: center;
  gap: 8px;
  overflow-wrap: anywhere;
}
.cover {
  width: min(170px, 46vw, 28dvh);
  aspect-ratio: 2/3;
  margin-bottom: 8px;
  border-radius: 10px;
  overflow: hidden;
  background: var(--wash);
}
.cover :deep(img),
.cover :deep(.placeholder) {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: grid;
  place-items: center;
}
@media (pointer: coarse) {
  .choices span {
    min-height: 44px;
  }
}
</style>
