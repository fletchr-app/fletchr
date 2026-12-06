<script setup lang="ts">
import { alertController } from '@ionic/vue'
import { watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { useAuth } from '@/composables/useAuth'
import { useTrainingVisibility } from '@/composables/useTrainingVisibility'
import { useWhatsNew } from '@/composables/useWhatsNew'
import { localStore } from '@/lib/local-store'
import { offersFriendsDefault } from '@/lib/profile'

// Once per phone, an archer who still has both levels at the old default `coaches` is asked whether to share with
// team and friends from now on, the default for new accounts since #232. Not under 18, not in local mode. Waits for
// "What's new" to be closed. Only the defaults change, sessions keep their own level. Remove a few releases after 0.39.
const KEY = 'friends_default_asked'

const { t } = useI18n()
const { api, status } = useAuth()
const { sync } = useTrainingVisibility()
const { pending } = useWhatsNew()
let busy = false

async function ask() {
  if (busy || status.value !== 'signedIn' || pending.value.length > 0) return
  busy = true
  try {
    if (await localStore.get(KEY)) return
    const { data } = await api.GET('/api/me/')
    if (!data) return // offline: ask at the next start
    if (!offersFriendsDefault(data.profile, new Date())) {
      await localStore.set(KEY, '1')
      return
    }
    const alert = await alertController.create({
      header: t('friendsDefault.title'),
      message: t('friendsDefault.text'),
      backdropDismiss: false,
      buttons: [
        { text: t('friendsDefault.no'), role: 'cancel' },
        { text: t('friendsDefault.yes'), role: 'confirm' },
      ],
    })
    await alert.present()
    const { role } = await alert.onDidDismiss()
    if (role === 'confirm') {
      const body = { profile: { training_visibility: 'friends' as const, equipment_visibility: 'friends' as const } }
      const { data: saved } = await api.PATCH('/api/me/', { body })
      if (!saved) return // not saved: ask again at the next start
      void sync()
    }
    await localStore.set(KEY, '1')
  } catch {
    // Offline or refused: ask again at the next start.
  } finally {
    busy = false
  }
}

watch([status, () => pending.value.length], () => void ask(), { immediate: true })
</script>

<template>
  <span hidden />
</template>
