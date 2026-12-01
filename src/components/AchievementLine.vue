<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import AchievementMark from '@/components/AchievementMark.vue'
import { achievementName, known, markOf } from '@/lib/achievements'

// What a session reached, on its card and its page: a small mark and the name of each (the number is hard to read that small).
const props = defineProps<{ keys: readonly string[] }>()
const { t, locale } = useI18n()
const items = computed(() => known(props.keys).map((key) => ({ key, mark: markOf(key)!, name: achievementName(t, key, locale.value) })))
</script>

<template>
  <div v-if="items.length" class="achievement-line" :aria-label="$t('achievements.reachedHere')">
    <span v-for="i in items" :key="i.key" class="item">
      <AchievementMark :mark="i.mark" :size="28" />
      {{ i.name }}
    </span>
  </div>
</template>

<style scoped>
.achievement-line {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  font-size: 0.875rem;
  font-weight: 600;
}
.item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
</style>
