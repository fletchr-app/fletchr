<script setup lang="ts">
import { IonButton, IonItem, IonLabel, IonList } from '@ionic/vue'
import { ref } from 'vue'

import AppPage from '@/components/AppPage.vue'
import ErrorText from '@/components/ErrorText.vue'
import { reachable } from '@/composables/reachability'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { errorMessage } from '@/lib/errors'

// The people you blocked, to lift a block (specs/design/blocking.md). Online only, like Friends.
const { api } = useAuth()
const blocked = useRemote(async () => (await api.GET('/api/blocks/')).data ?? null)
const error = ref('')

async function lift(id: number) {
  error.value = ''
  try {
    const { error: failure, response } = await api.DELETE('/api/people/{user_id}/block/', { params: { path: { user_id: id } } })
    if (!response.ok) error.value = errorMessage(failure)
  } catch {
    error.value = errorMessage(undefined)
  }
  blocked.reload()
}
</script>

<template>
  <AppPage :title="$t('block.listTitle')">
    <div class="screen">
      <div class="faint">{{ $t('block.explain') }}</div>
      <div v-if="!reachable" class="faint">{{ $t('friends.offline') }}</div>
      <ErrorText :message="error" />
      <IonList v-if="blocked.data.value" inset>
        <div v-if="blocked.data.value.length === 0" class="faint px-3 py-2">{{ $t('block.none') }}</div>
        <IonItem v-for="p in blocked.data.value" :key="p.id" lines="full">
          <IonLabel>{{ p.name }}</IonLabel>
          <IonButton slot="end" size="small" fill="outline" @click="lift(p.id)">{{ $t('block.lift') }}</IonButton>
        </IonItem>
      </IonList>
      <ErrorText v-else-if="blocked.error.value" :message="blocked.error.value" />
    </div>
  </AppPage>
</template>
