<script setup lang="ts">
import { shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import AchievementMark from '@/components/AchievementMark.vue'
import CelebrationBurst from '@/components/CelebrationBurst.vue'
import CelebrationSheet from '@/components/CelebrationSheet.vue'
import { useAchievements } from '@/composables/useAchievements'
import { achievementName, markOf } from '@/lib/achievements'

// New achievements, once, after the server awarded them (specs/design/achievements.md). OK counts them as seen.
const { pending, dismiss } = useAchievements()
const { t, locale } = useI18n()

// `pending` is empty as soon as OK is tapped; the marks stay until the window has closed.
const shown = shallowRef(pending.value)
watch(pending, (next) => {
  if (next.length) shown.value = next
})

const STAGGER_MS = 250
const LABEL = 52 // px: the gap and two lines
</script>

<template>
  <CelebrationSheet :open="pending.length > 0" :title="$t(shown.length === 1 ? 'achievements.newOne' : 'achievements.newMany')" :count="shown.length" :label="LABEL" @close="dismiss">
    <template #default="{ size }">
      <div v-for="(a, i) in shown" :key="a.key" class="text-center" :style="{ width: `${size}px`, height: `${size + LABEL}px` }">
        <CelebrationBurst :size="size" :delay="i * STAGGER_MS">
          <AchievementMark :mark="markOf(a.key)!" :size="size" />
        </CelebrationBurst>
        <div class="fw-semibold lh-sm pt-2">{{ achievementName(t, a.key, locale) }}</div>
      </div>
    </template>
  </CelebrationSheet>
</template>
