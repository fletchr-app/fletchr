<script setup lang="ts">
import { IonContent, IonFooter, IonModal } from '@ionic/vue'
import { ref } from 'vue'

import AppButton from '@/components/AppButton.vue'
import { useElementSize } from '@/composables/useElementSize'
import { largestTiles } from '@/lib/largest-tiles'

// The fullscreen window for something reached (AchievementsSheet, BadgeSheet): the title, the marks as large as they fit, OK at
// the bottom. The slot gets the side of a mark in px; `label` is the room each one keeps below it. `text` is for a text below all.
const props = withDefaults(defineProps<{ open: boolean; title: string; count?: number; label?: number }>(), { count: 1, label: 0 })
const emit = defineEmits<{ close: [] }>()

const GAP = 16
const stage = ref<HTMLElement | null>(null)
const box = useElementSize(stage)
const side = () => largestTiles(props.count, box.value.width, box.value.height, props.label, GAP)
</script>

<template>
  <IonModal class="celebration-sheet" :is-open="open" @did-dismiss="emit('close')">
    <IonContent :scroll-y="false">
      <div class="page">
        <h1 class="h3 m-0 text-center">{{ title }}</h1>
        <div ref="stage" class="stage" :style="{ gap: `${GAP}px` }"><slot v-if="side() > 0" :size="side()" /></div>
        <slot name="text" />
      </div>
    </IonContent>
    <IonFooter>
      <div class="footer"><AppButton @click="emit('close')">{{ $t('achievements.ok') }}</AppButton></div>
    </IonFooter>
  </IonModal>
</template>

<style scoped>
.celebration-sheet { --width: 100%; --height: 100%; --border-radius: 0; }
/* Sparks may fly past the edge, they are cut off there and never make the page scroll. */
.page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: 100%;
  padding: calc(24px + var(--ion-safe-area-top, 0px)) 16px 16px;
  overflow: hidden;
}
.stage { display: flex; flex: 1; flex-wrap: wrap; align-content: center; justify-content: center; min-height: 0; }
.footer { max-width: 600px; margin: 0 auto; padding: 8px 16px calc(8px + env(safe-area-inset-bottom)); }
</style>
