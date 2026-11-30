<script setup lang="ts">
import { IonButton, IonInput } from '@ionic/vue'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import { errorMessage } from '@/lib/errors'

import { useWebAuth } from '../useWebAuth'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { signIn } = useWebAuth()

const email = ref('')
const password = ref('')
const busy = ref(false)
const error = ref<string | null>(null)

async function submit() {
  busy.value = true
  error.value = null
  try {
    const refused = await signIn(email.value, password.value)
    if (refused !== null) error.value = errorMessage(refused)
    else {
      const next = typeof route.query.next === 'string' && route.query.next.startsWith('/') ? route.query.next : '/'
      await router.replace(next)
    }
  } catch {
    error.value = t('common.serverNotReachable')
  }
  busy.value = false
}
</script>

<template>
  <main class="web-sign-in">
    <form class="web-card" @submit.prevent="submit">
      <h1>{{ t('web.title') }}</h1>
      <p class="web-muted">{{ t('web.signInIntro') }}</p>
      <IonInput v-model="email" type="email" autocomplete="username" :label="t('auth.signIn.email')" label-placement="stacked" fill="outline" required />
      <IonInput v-model="password" type="password" autocomplete="current-password" :label="t('auth.signIn.password')" label-placement="stacked" fill="outline" required />
      <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
      <IonButton type="submit" expand="block" :disabled="busy || !email || !password">{{ t('auth.signIn.button') }}</IonButton>
      <p class="web-muted small mb-0">{{ t('web.forgot') }}</p>
      <p class="web-muted small mb-0">{{ t('web.google') }}</p>
    </form>
  </main>
</template>
