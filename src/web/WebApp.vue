<script setup lang="ts">
import { IonApp } from '@ionic/vue'
import { watch } from 'vue'
import { RouterView, useRouter } from 'vue-router'

import { useWebAuth } from './useWebAuth'

// IonApp only as the frame Ionic's overlays (alerts, toasts) need; the pages are plain vue-router views.
const router = useRouter()
const { signedIn } = useWebAuth()
// The cookie was revoked or ran out (noticed at the next request): back to the sign-in page.
watch(signedIn, (now, before) => {
  if (before && !now) void router.replace({ name: 'sign-in' })
})
</script>

<template>
  <IonApp class="web-app">
    <RouterView />
  </IonApp>
</template>
