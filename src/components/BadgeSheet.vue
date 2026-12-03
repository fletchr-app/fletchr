<script setup lang="ts">
import BadgeIcon from '@/components/BadgeIcon.vue'
import CelebrationBurst from '@/components/CelebrationBurst.vue'
import CelebrationSheet from '@/components/CelebrationSheet.vue'
import { useBadgeCelebration } from '@/composables/useBadgeCelebration'

// A new badge, after a tap on its notification (specs/design/checklists-and-badges.md, "Push").
const { badge, open } = useBadgeCelebration()
</script>

<template>
  <CelebrationSheet :open="open" :title="$t('badges.newBadge')" @close="open = false">
    <template #default="{ size }">
      <CelebrationBurst v-if="badge" :size="size">
        <BadgeIcon :icon="badge.icon" :color="badge.color" :name="badge.name" :size="size" />
      </CelebrationBurst>
    </template>
    <template #text>
      <div v-if="badge" class="d-flex flex-column gap-2 text-center">
        <div class="h4 m-0">{{ badge.name }}</div>
        <div v-if="badge.description" class="text-pre">{{ badge.description }}</div>
        <div class="muted">
          {{ $t('badges.awardedBy', { team: badge.team_name, name: badge.awarded_by_name || $t('badges.formerCoach'), date: new Date(badge.awarded_at).toLocaleDateString($i18n.locale) }) }}
        </div>
      </div>
    </template>
  </CelebrationSheet>
</template>
