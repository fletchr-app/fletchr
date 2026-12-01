<script setup lang="ts">
import { computed } from 'vue'

import BadgeIcon from '@/components/BadgeIcon.vue'
import type { HeldBadge } from '@/lib/badges'

// The badges of a person as small marks next to their name (roster, members, coach overview). At most a few; the rest as a count.
const MAX = 4
const props = defineProps<{ badges?: HeldBadge[] }>()
const shown = computed(() => (props.badges ?? []).slice(0, MAX))
const more = computed(() => Math.max(0, (props.badges?.length ?? 0) - MAX))
</script>

<template>
  <span v-if="shown.length" class="badge-strip">
    <BadgeIcon v-for="b in shown" :key="b.id" :icon="b.icon" :color="b.color" :name="b.name" :size="18" />
    <span v-if="more" class="faint small">+{{ more }}</span>
  </span>
</template>

<style scoped>
.badge-strip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-left: 6px;
  vertical-align: middle;
}
</style>
