<script setup lang="ts">
import { IonItem, IonLabel, IonList } from '@ionic/vue'

// The first step of "New checklist" and "New form" (#202): start empty or from one that ships with Fletchr. The page loads
// the offers and fills the editor with the one picked; nothing is saved until the coach saves it as the team's own.
// Shared by the app and the browser, so no Capacitor import.
defineProps<{ starters: { key: string; name: string; description: string; summary: string }[] | null; loading?: boolean; error?: string | null }>()
defineEmits<{ pick: [key: string | null] }>()
</script>

<template>
  <div class="d-flex flex-column gap-2">
    <div class="muted">{{ $t('starters.hint') }}</div>
    <IonList inset class="m-0">
      <IonItem button detail lines="full" data-starter="empty" @click="$emit('pick', null)">
        <IonLabel class="ion-text-wrap">
          <h3>{{ $t('starters.empty') }}</h3>
          <p>{{ $t('starters.emptyHint') }}</p>
        </IonLabel>
      </IonItem>
      <IonItem v-for="s in starters ?? []" :key="s.key" button detail lines="full" :data-starter="s.key" @click="$emit('pick', s.key)">
        <IonLabel class="ion-text-wrap">
          <h3>{{ s.name }}</h3>
          <p>{{ s.description }}</p>
          <p>{{ s.summary }}</p>
        </IonLabel>
      </IonItem>
    </IonList>
    <div v-if="loading && !starters" class="faint">{{ $t('common.loading') }}</div>
    <div v-else-if="error" class="faint">{{ $t('starters.notLoaded') }}</div>
  </div>
</template>
