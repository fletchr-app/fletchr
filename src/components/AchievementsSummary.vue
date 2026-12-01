<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { RouteLocationRaw } from 'vue-router'

import AchievementMark from '@/components/AchievementMark.vue'
import SectionLink from '@/components/SectionLink.vue'
import { achievementName, type ListGroup, type Progress, streakLine } from '@/lib/achievements'

// The achievements on a profile: every one reached as a small mark, in the order of the catalogue, and for yourself the running
// streak. A tap opens the page with all of them and the progress (AchievementsView). Someone else without any shows nothing.
const props = defineProps<{ groups: ListGroup[]; progress?: Progress | null; own: boolean; to: RouteLocationRaw }>()
const { t, locale } = useI18n()

const reached = computed(() => props.groups.flatMap((g) => g.items).filter((i) => i.reached))
const streak = computed(() => streakLine(t, props.progress ?? null, locale.value))
</script>

<template>
  <div v-if="own || reached.length" class="d-flex flex-column gap-2">
    <div class="d-flex align-items-center justify-content-between">
      <h2 class="h5 m-0">{{ $t('achievements.title') }}</h2>
      <SectionLink :to="to" />
    </div>
    <router-link v-if="reached.length" :to="to" class="marks text-reset">
      <AchievementMark v-for="i in reached" :key="i.mark.key" :mark="i.mark" :size="34" :title="achievementName(t, i.mark.key, locale)" />
    </router-link>
    <div v-else class="muted">{{ $t('achievements.none') }}</div>
    <div v-if="streak" class="muted">{{ streak }}</div>
  </div>
</template>

<style scoped>
.marks {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
</style>
