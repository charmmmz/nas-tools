<script setup lang="ts">
import { ref } from 'vue'
import { ChevronDown } from '@lucide/vue'
import ProviderMark from './ProviderMark.vue'
import type { filmScores } from './providerMarks'

defineProps<{ ratings: ReturnType<typeof filmScores>; compact?: boolean }>()
const expanded = ref(false)
</script>

<template>
  <div v-if="ratings.length" class="score-strip" :class="{ compact, expanded }" aria-label="影片评分">
    <div class="scores" :class="{ few: ratings.length < 4 }">
      <component
        v-for="r in compact ? ratings.slice(0, 2) : ratings"
        :key="r.name"
        :is="r.href ? 'a' : 'span'"
        :href="r.href"
        :target="r.href && '_blank'"
        rel="noopener noreferrer"
        class="rating"
        :title="r.label"
        :aria-label="r.label + ' ' + r.display"
      >
        <strong>{{ r.display }}</strong>
        <span :data-source="r.name">
          <ProviderMark :name="r.name" /><span>{{ r.label }}</span>
        </span>
      </component>
    </div>
    <button
      v-if="!compact && ratings.length > 4"
      class="more"
      type="button"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      {{ expanded ? '收起评分' : '全部 ' + ratings.length + ' 项评分' }}<ChevronDown />
    </button>
  </div>
</template>

<style scoped>
.score-strip {
  container: scores / inline-size;
  margin-block: 23px;
}
.scores {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  row-gap: 20px;
}
.scores.few,
.compact .scores {
  display: flex;
  flex-wrap: wrap;
  gap: 14px 0;
}
.rating {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  gap: 6px;
  min-width: 0;
  position: relative;
  color: var(--ink);
  text-decoration: none;
  text-align: center;
}
.rating:not(:nth-child(4n + 1))::before {
  content: '';
  position: absolute;
  left: 0;
  height: 65%;
  width: 1px;
  background: var(--line);
}
.few .rating {
  flex: 1;
  max-width: 150px;
  min-width: min(80px, 100%);
}
.rating strong {
  font: 600 26px/1.1 var(--latin);
  font-variant-numeric: lining-nums tabular-nums;
}
.rating > span {
  display: flex;
  align-items: center;
  height: var(--provider-size, 18px);
  color: var(--quiet);
  font-size: 12px;
  font-weight: 550;
}
/* Compensate for the different amounts of whitespace in each square SVG. */
[data-source='tmdb'] .provider-mark {
  --provider-size: 24px;
}
[data-source='rotten_popcorn'] .provider-mark {
  --provider-size: 21px;
}
:is([data-source='letterboxd'], [data-source='myanimelist']) .provider-mark {
  --provider-size: 28px;
}
[data-source='imdb'] .provider-mark {
  --provider-size: 16px;
  width: calc(var(--provider-size, 18px) * 1.9);
  -webkit-mask-size: auto 230%;
  mask-size: auto 230%;
}
.rating .provider-mark + span {
  display: none;
}
@media (forced-colors: active) {
  .rating .provider-mark {
    display: none;
  }
  .rating .provider-mark + span {
    display: inline;
  }
}
.rating:is(a:hover, a:focus-visible) {
  --mark-ink: var(--signal);
  color: var(--signal);
}
.compact {
  container-type: normal;
  margin: 4px 0;
  flex: 1;
}
.compact .rating {
  flex: none;
  flex-direction: row-reverse;
  padding-right: 12px;
  min-height: 44px;
}
.compact .rating::before {
  display: none;
}
.compact .rating strong {
  font-size: 17px;
}
.score-strip button.more {
  display: none;
}
@container scores (max-width:480px) {
  .rating::before {
    display: none;
  }
  .rating > span {
    font-size: 11px;
  }
  .rating strong {
    font-size: 23px;
  }
  .score-strip:not(.expanded) .rating:nth-child(n + 5) {
    display: none;
  }
  .score-strip button.more {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    margin: 4px auto -10px;
    min-height: 44px;
    font-size: 13px;
    font-weight: 600;
    color: var(--signal);
  }
  .more svg {
    width: 14px;
  }
  .more[aria-expanded='true'] svg {
    transform: rotate(180deg);
  }
}
@container scores (max-width:349px) {
  .scores {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
