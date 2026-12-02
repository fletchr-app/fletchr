<script setup lang="ts">
import { IonButton, IonInput } from '@ionic/vue'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import { currentLanguage } from '@/i18n'
import { errorMessage } from '@/lib/errors'
import { googleErrorKey } from '@/lib/google-errors'
import { type GoogleTrip, googleAuthUrl, isCancelled, randomValue, readGoogleReturn } from '@/lib/google-redirect'

import { useWebAuth } from '../useWebAuth'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { api, signIn, signInWithGoogle } = useWebAuth()

const email = ref('')
const password = ref('')
const busy = ref(false)
const error = ref<string | null>(null)
const googleClientId = ref('')

// Google's page sends the browser back here; the address must match a redirect URI of the Web client exactly.
const REDIRECT_URI = `${window.location.origin}${import.meta.env.BASE_URL}sign-in`
const TRIP_KEY = 'fletchr.googleTrip'

// Back from Google: the ID token is in the fragment. Out of the address at once (history, bookmarks), read once in setup.
const answer = readGoogleReturn(window.location.hash)
if (answer) window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search)

function nextPath(next: unknown) {
  return typeof next === 'string' && next.startsWith('/') ? next : '/'
}

async function submit() {
  busy.value = true
  error.value = null
  try {
    const refused = await signIn(email.value, password.value)
    if (refused !== null) error.value = errorMessage(refused)
    else await router.replace(nextPath(route.query.next))
  } catch {
    error.value = t('common.serverNotReachable')
  }
  busy.value = false
}

/** Off to Google's page; `state` and `nonce` are new for each trip and wait in this tab's sessionStorage. */
function toGoogle() {
  const trip: GoogleTrip = { state: randomValue(), nonce: randomValue(), next: nextPath(route.query.next) }
  sessionStorage.setItem(TRIP_KEY, JSON.stringify(trip))
  busy.value = true
  window.location.assign(googleAuthUrl(googleClientId.value, REDIRECT_URI, trip, currentLanguage()))
}

function takeTrip(): GoogleTrip | null {
  const stored = sessionStorage.getItem(TRIP_KEY)
  sessionStorage.removeItem(TRIP_KEY)
  try {
    return stored ? (JSON.parse(stored) as GoogleTrip) : null
  } catch {
    return null
  }
}

async function backFromGoogle(back: NonNullable<typeof answer>) {
  const trip = takeTrip()
  // No trip of this tab or another state: not an answer to our own click (perhaps a link with somebody else's token).
  if (!trip || back.state !== trip.state) {
    error.value = t('auth.google.failed')
    return
  }
  if ('error' in back) {
    if (!isCancelled(back)) error.value = t('auth.google.failed')
    return
  }
  busy.value = true
  try {
    const refused = await signInWithGoogle(back.idToken, trip.nonce)
    if (refused === null) await router.replace(trip.next)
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

onMounted(async () => {
  if (answer) await backFromGoogle(answer)
  // The button only where the server offers Google sign-in (its health answer names the web client ID).
  const { data } = await api.GET('/api/health/').catch(() => ({ data: undefined }))
  googleClientId.value = data?.google_client_id ?? ''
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
      <!-- Google's branding guidelines: its "G" in colour, its wording, light and dark (developers.google.com/identity/branding-guidelines). -->
      <button v-if="googleClientId" type="button" class="web-google-button" :disabled="busy" @click="toGoogle">
        <svg viewBox="0 0 48 48" width="20" height="20" aria-hidden="true">
          <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
          <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
          <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
          <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
        </svg>
        <span>{{ t('auth.google.signIn') }}</span>
      </button>
    </form>
  </main>
</template>
