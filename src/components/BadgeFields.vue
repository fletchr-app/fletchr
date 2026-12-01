<script setup lang="ts">
import { IonIcon } from '@ionic/vue'

import BadgeIcon from '@/components/BadgeIcon.vue'
import FormField from '@/components/FormField.vue'
import { BADGE_COLORS, BADGE_ICONS, badgeColor, type BadgeDraft, badgeIcon } from '@/lib/badges'

// The fields of a badge (preview, name, description, icon, colour), shared by the phone's badge editor and the browser's.
// Saving and deleting are the page's; nothing here imports Capacitor (web-coach-tools.md).
const draft = defineModel<BadgeDraft>({ required: true })
</script>

<template>
  <div class="d-flex justify-content-center">
    <BadgeIcon :icon="draft.icon" :color="draft.color" :name="draft.name" :size="72" />
  </div>
  <FormField v-model="draft.name" :label="$t('badges.name')" capitalize="sentences" />
  <FormField v-model="draft.description" :label="$t('badges.description')" capitalize="sentences" multiline />
  <div>
    <div class="mb-2">{{ $t('badges.icon') }}</div>
    <div class="d-flex flex-wrap gap-2">
      <button
        v-for="i in BADGE_ICONS"
        :key="i"
        type="button"
        class="pick"
        :class="{ chosen: draft.icon === i }"
        :aria-pressed="draft.icon === i"
        :aria-label="i"
        :data-icon="i"
        @click="draft.icon = i"
      >
        <IonIcon :icon="badgeIcon(i)" aria-hidden="true" />
      </button>
    </div>
  </div>
  <div>
    <div class="mb-2">{{ $t('badges.color') }}</div>
    <div class="d-flex flex-wrap gap-2">
      <button
        v-for="c in BADGE_COLORS"
        :key="c"
        type="button"
        class="pick swatch"
        :class="{ chosen: draft.color === c }"
        :style="{ background: badgeColor(c) }"
        :aria-pressed="draft.color === c"
        :aria-label="$t(`badges.colors.${c}`)"
        :data-color="c"
        @click="draft.color = c"
      />
    </div>
  </div>
</template>

<style scoped>
.pick {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  font-size: 22px;
  border: 1px solid var(--chart-border);
  border-radius: 50%;
  background: none;
  color: inherit;
  cursor: pointer;
}
.pick.chosen {
  outline: 3px solid var(--ion-color-primary);
  outline-offset: 2px;
}
.swatch {
  border: none;
}
</style>
