<script setup lang="ts">
import { IonButton, IonInput } from '@ionic/vue'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import { currentLanguage } from '@/i18n'
import { errorMessage } from '@/lib/errors'
import { googleErrorKey } from '@/lib/google-errors'

import { renderGoogleButton } from '../google'
import { useWebAuth } from '../useWebAuth'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { api, signIn, signInWithGoogle } = useWebAuth()

const email = ref('')
const password = ref('')
const busy = ref(false)
const error = ref<string | null>(null)
const googleButton = ref<HTMLElement | null>(null)

async function signedIn() {
  const next = typeof route.query.next === 'string' && route.query.next.startsWith('/') ? route.query.next : '/'
  await router.replace(next)
}

async function submit() {
  busy.value = true
  error.value = null
  try {
    const refused = await signIn(email.value, password.value)
    if (refused !== null) error.value = errorMessage(refused)
    else await signedIn()
  } catch {
    error.value = t('common.serverNotReachable')
  }
  busy.value = false
}

async function google(idToken: string) {
  busy.value = true
  error.value = null
  try {
    const refused = await signInWithGoogle(idToken)
    if (refused === null) await signedIn()
    else {
      // No registration here: an unknown Google account is sent to the app, not asked for an invite code.
      const key = googleErrorKey(refused)
      error.value = key === 'auth.google.noAccount' ? t('web.googleNoAccount') : key ? t(key) : errorMessage(refused)
    }
  } catch {
    error.value = t('common.serverNotReachable')
  }
  busy.value = false
}

// The button only where the server offers Google sign-in (its health answer names the web client ID).
onMounted(async () => {
  const { data } = await api.GET('/api/health/').catch(() => ({ data: undefined }))
  if (!data?.google_client_id || !googleButton.value) return
  try {
    await renderGoogleButton(googleButton.value, data.google_client_id, currentLanguage(), google)
  } catch {
    error.value = t('web.googleUnavailable') // blocked by the browser or an extension, or offline
  }
})
</script>

<template>
  <main class="web-sign-in">
    <form class="web-card" @submit.prevent="submit">
      <h1>{{ t('web.title') }}</h1>
      <IonInput v-model="email" type="email" autocomplete="username" :label="t('auth.signIn.email')" label-placement="stacked" fill="outline" required />
      <IonInput v-model="password" type="password" autocomplete="current-password" :label="t('auth.signIn.password')" label-placement="stacked" fill="outline" required />
      <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
      <IonButton type="submit" expand="block" :disabled="busy || !email || !password">{{ t('auth.signIn.button') }}</IonButton>
      <p class="web-muted small mb-0">{{ t('web.forgot') }}</p>
      <div ref="googleButton" class="web-google" />
    </form>
  </main>
</template>
