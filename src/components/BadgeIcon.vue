<script setup lang="ts">
import { IonIcon } from '@ionic/vue'

import { badgeColor, badgeIcon } from '@/lib/badges'

// A badge as a round coloured mark with its icon (specs/design/checklists-and-badges.md). The name is the label for screen
// readers; it is shown as text where there is room.
withDefaults(defineProps<{ icon: string; color: string; name: string; size?: number }>(), { size: 32 })
</script>

<template>
  <span class="badge-mark" role="img" :aria-label="name" :title="name" :style="{ background: badgeColor(color), width: `${size}px`, height: `${size}px`, fontSize: `${Math.round(size * 0.56)}px` }">
    <IonIcon :icon="badgeIcon(icon)" aria-hidden="true" />
  </span>
</template>

<style scoped>
.badge-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  border-radius: 50%;
  color: #fff;
}
</style>
