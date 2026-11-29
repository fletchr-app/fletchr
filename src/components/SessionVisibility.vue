<script setup lang="ts">
import { IonSelect, IonSelectOption } from '@ionic/vue'

import { VISIBILITIES, type Visibility } from '@/lib/log-model'

// Who sees a session: only the archer, also their coaches, their whole team, or team and friends (the feed). A select box, since four chips
// wrap. Only the archer's own session on this device; the choice is saved with the rest of the screen. A session nobody chose for shows the
// archer's default from Settings.
const level = defineModel<Visibility>({ required: true })
</script>

<template>
  <div>
    <IonSelect
      v-model="level"
      :label="$t('visibility.sessionLabel')"
      label-placement="stacked"
      fill="outline"
      interface="action-sheet" :cancel-text="$t('common.cancel')"
    >
      <IonSelectOption v-for="v in VISIBILITIES" :key="v" :value="v">{{ $t(`visibility.${v}`) }}</IonSelectOption>
    </IonSelect>
    <div class="faint">{{ $t(`visibility.sessionHint.${level}`) }}</div>
  </div>
</template>
