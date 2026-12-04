<script setup lang="ts">
import AppPage from '@/components/AppPage.vue'
import { IonIcon, onIonViewWillEnter } from '@ionic/vue'
import { logoApple } from 'ionicons/icons'
import { ref } from 'vue'
import { RouterLink } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import BrandMark from '@/components/BrandMark.vue'
import ErrorText from '@/components/ErrorText.vue'
import FormField from '@/components/FormField.vue'
import { useAuth } from '@/composables/useAuth'
import { useServer } from '@/composables/useServer'

const { signIn, googleAvailable, signInWithGoogle, appleAvailable, signInWithApple, isLocal, switchServer } = useAuth()
const { url } = useServer()

// This screen always signs in at the official server; a custom address from an earlier visit is dropped.
onIonViewWillEnter(() => void switchServer(null))
const email = ref('')
const password = ref('')
const error = ref<string | null>(null)
const busy = ref(false)

async function submit() {
  busy.value = true
  error.value = await signIn(email.value, password.value)
  busy.value = false
}

async function google() {
  busy.value = true
  error.value = (await signInWithGoogle()).error
  busy.value = false
}

async function apple() {
  busy.value = true
  error.value = (await signInWithApple()).error
  busy.value = false
}
</script>

<template>
  <AppPage :title="$t('auth.signIn.title')" :back="false" :mark="false">
    <div class="screen">
      <BrandMark :size="88" class="align-self-center mt-3" />
      <FormField v-model="email" :label="$t('auth.signIn.email')" type="email" inputmode="email" autocomplete="email" />
      <FormField v-model="password" :label="$t('auth.signIn.password')" type="password" autocomplete="current-password" @enter="submit" />
      <ErrorText :message="error" />
      <AppButton :busy="busy" @click="submit">{{ $t('auth.signIn.button') }}</AppButton>
      <AppButton v-if="appleAvailable" secondary :busy="busy" @click="apple"><IonIcon slot="start" :icon="logoApple" />{{ $t('auth.apple.signIn') }}</AppButton>
      <AppButton v-if="googleAvailable" secondary :busy="busy" @click="google">{{ $t('auth.google.signIn') }}</AppButton>
      <RouterLink to="/reset-password">{{ $t('auth.signIn.forgot') }}</RouterLink>
      <RouterLink to="/register">{{ $t('auth.signIn.haveInvite') }}</RouterLink>
      <template v-if="isLocal">
        <div class="muted pt-3 border-top">{{ $t('local.signInText') }}</div>
        <AppButton secondary router-link="/">{{ $t('local.backToApp') }}</AppButton>
      </template>
      <div class="muted">{{ $t('auth.signIn.server', { url }) }}</div>
      <RouterLink to="/sign-in/custom">{{ $t('auth.signIn.customServer') }}</RouterLink>
    </div>
  </AppPage>
</template>
