<script setup lang="ts">
import { IonContent, IonHeader, IonModal, IonTitle, IonToolbar } from '@ionic/vue'
import { useI18n } from 'vue-i18n'

import AchievementMark from '@/components/AchievementMark.vue'
import AppButton from '@/components/AppButton.vue'
import { useAchievements } from '@/composables/useAchievements'
import { achievementName, markOf } from '@/lib/achievements'

// New achievements, once, after the server awarded them (specs/design/achievements.md). OK counts them as seen.
const { pending, dismiss } = useAchievements()
const { t, locale } = useI18n()
</script>

<template>
  <IonModal :is-open="pending.length > 0" @did-dismiss="dismiss">
    <IonHeader>
      <IonToolbar>
        <IonTitle>{{ $t(pending.length === 1 ? 'achievements.newOne' : 'achievements.newMany') }}</IonTitle>
      </IonToolbar>
    </IonHeader>
    <IonContent>
      <div class="screen">
        <div class="d-flex flex-wrap justify-content-center gap-4 py-2">
          <div v-for="a in pending" :key="a.key" class="d-flex flex-column align-items-center gap-1 text-center">
            <AchievementMark :mark="markOf(a.key)!" :size="96" />
            <div class="fw-semibold">{{ achievementName(t, a.key, locale) }}</div>
          </div>
        </div>
        <AppButton @click="dismiss">{{ $t('achievements.ok') }}</AppButton>
      </div>
    </IonContent>
  </IonModal>
</template>
