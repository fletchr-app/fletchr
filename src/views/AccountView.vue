<script setup lang="ts">
import { alertController, onIonViewWillEnter } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import ErrorText from '@/components/ErrorText.vue'
import FormField from '@/components/FormField.vue'
import { useAuth } from '@/composables/useAuth'
import type { Proof } from '@/composables/useProof'
import type { components } from '@/lib/api-types'
import { emailAddressError, newPasswordError, passwordFormError } from '@/lib/account'
import { errorMessage } from '@/lib/errors'
import type { SocialProvider } from '@/lib/proof-provider'
import { isRelayAddress, proofProviderHere, providerRows } from '@/lib/sign-in-methods'
import { appleCredentials, googleIdToken } from '@/lib/social-login'

// The sign-in of the account (ADR 0013): the ways in (password, Google, Apple), the email address and the password.
// Every change needs the proof that it is the owner: the current password, or for an account without one a fresh Google or Apple sign-in.
const { t } = useI18n()
const { api, replaceTokens, googleAvailable, appleAvailable } = useAuth()

type Me = components['schemas']['Me']
const me = ref<Pick<Me, 'email' | 'has_password' | 'sign_in_providers' | 'pending_email'>>({ email: '', has_password: true, sign_in_providers: [], pending_email: null })
const loaded = ref(false)
function take(data: Me) {
  me.value = { email: data.email, has_password: data.has_password, sign_in_providers: data.sign_in_providers, pending_email: data.pending_email ?? null }
  loaded.value = true
}

onIonViewWillEnter(async () => {
  try {
    const { data } = await api.GET('/api/me/')
    if (data) take(data)
  } catch {
    // Offline: the address stays empty.
  }
})

const NAMES: Record<SocialProvider, string> = { google: 'Google', apple: 'Apple' }
const available = computed(() => ({ google: googleAvailable.value, apple: appleAvailable.value }))
const rows = computed(() => (loaded.value ? providerRows(me.value, available.value) : []))
const proofProvider = computed(() => proofProviderHere(me.value, available.value))
/** A password-less account whose providers have no button on this phone (Apple on Android) cannot prove anything here. */
const cannotProve = computed(() => loaded.value && !me.value.has_password && proofProvider.value === null)

// One state per section, so a message sits under the form it belongs to.
type Section = { busy: boolean; error: string | null; done: string | null }
const sections = { methods: ref<Section>(blank()), email: ref<Section>(blank()), password: ref<Section>(blank()) }
function blank(): Section {
  return { busy: false, error: null, done: null }
}

/** A Google or Apple sheet failed (not cancelled): its own message, not "server not reachable". */
class SheetFailed extends Error {
  constructor(readonly provider: SocialProvider) {
    super(provider)
  }
}
/** Cancelled sheet: nothing to say. */
const CANCELLED = Symbol('cancelled')

async function run(section: keyof typeof sections, work: () => Promise<string | null | typeof CANCELLED>, done: string) {
  const state = sections[section]
  state.value = { busy: true, error: null, done: null }
  try {
    const failure = await work()
    if (failure === CANCELLED) state.value = blank()
    else state.value = failure ? { busy: false, error: failure, done: null } : { busy: false, error: null, done }
  } catch (e) {
    const error = e instanceof SheetFailed ? t('account.methods.sheetFailed', { provider: NAMES[e.provider] }) : t('common.serverNotReachable')
    state.value = { busy: false, error, done: null }
  }
}

/** A fresh token of `provider` from its sheet, as the body fields of a proof or a link; null when the person cancels. */
async function tokenOf(provider: SocialProvider): Promise<{ id_token: string; nonce?: string } | null> {
  try {
    if (provider === 'apple') {
      const creds = await appleCredentials()
      return creds ? { id_token: creds.idToken, nonce: creds.nonce } : null
    }
    const idToken = await googleIdToken()
    return idToken ? { id_token: idToken } : null
  } catch {
    throw new SheetFailed(provider)
  }
}

/** The current password from a dialog, so the page needs no password field per section; null when the person cancels. */
async function askPassword(): Promise<string | null> {
  const alert = await alertController.create({
    header: t('account.passwordPrompt'),
    inputs: [{ name: 'password', type: 'password', placeholder: t('account.currentPassword'), attributes: { autocomplete: 'current-password' } }],
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      // An empty field keeps the dialog open.
      { text: t('account.confirm'), role: 'confirm', handler: (values: { password: string }) => !!values.password },
    ],
  })
  await alert.present()
  const { role, data } = await alert.onDidDismiss<{ values: { password: string } }>()
  return role === 'confirm' && data?.values.password ? data.values.password : null
}

/** The proof of the account: the password from the dialog, or the sheet of a linked provider. Null when the person cancels either. */
async function accountProof(): Promise<Proof | null> {
  if (me.value.has_password) {
    const password = await askPassword()
    return password === null ? null : { password }
  }
  const provider = proofProvider.value
  if (!provider) return null
  const token = await tokenOf(provider)
  if (!token) return null
  return provider === 'apple' ? { provider: 'apple', id_token: token.id_token, nonce: token.nonce ?? '', authorization_code: '' } : { id_token: token.id_token }
}

// --- ways in -----------------------------------------------------------------------------------------

const proofHint = computed(() => (proofProvider.value ? t('account.methods.confirmWith', { provider: NAMES[proofProvider.value] }) : ''))

const link = (provider: SocialProvider) =>
  run('methods', async () => {
    const proof = await accountProof()
    if (!proof) return CANCELLED
    const token = await tokenOf(provider)
    if (!token) return CANCELLED
    const { data, error } = await api.POST('/api/me/identities/', { body: { ...proof, link: { provider, ...token } } })
    if (!data) return errorMessage(error)
    take(data)
    return null
  }, t('account.methods.linked', { provider: NAMES[provider] }))

const remove = (provider: SocialProvider) =>
  run('methods', async () => {
    const proof = await accountProof()
    if (!proof) return CANCELLED
    const { data, error } = await api.POST('/api/me/identities/{provider}/remove/', { params: { path: { provider } }, body: proof })
    if (!data) return errorMessage(error)
    take(data)
    return null
  }, t('account.methods.removed', { provider: NAMES[provider] }))

// --- email -------------------------------------------------------------------------------------------

const newEmail = ref('')
const changeEmail = () =>
  run('email', async () => {
    const problem = emailAddressError(newEmail.value, me.value.email)
    if (problem) return t(problem.key, problem.params ?? {})
    const proof = await accountProof()
    if (!proof) return CANCELLED
    const { data, error } = await api.POST('/api/me/email/', { body: { ...proof, new_email: newEmail.value.trim() } })
    if (!data) return errorMessage(error)
    take(data)
    newEmail.value = ''
    return null
  }, t('account.codeSent'))

const emailCode = ref('')
const confirmEmail = () =>
  run('email', async () => {
    if (!emailCode.value.trim()) return t('account.errors.codeRequired')
    const { data, error } = await api.POST('/api/me/email/confirm/', { body: { code: emailCode.value.trim() } })
    if (!data) return errorMessage(error)
    take(data)
    emailCode.value = ''
    return null
  }, t('account.emailChanged'))

// --- password ----------------------------------------------------------------------------------------

const currentPassword = ref('')
const newPassword = ref('')
const repeatPassword = ref('')
const changePassword = () =>
  run('password', async () => {
    const problem = passwordFormError(currentPassword.value, newPassword.value, repeatPassword.value)
    if (problem) return t(problem.key, problem.params ?? {})
    const { data, error } = await api.POST('/api/me/password/', {
      body: { current_password: currentPassword.value, new_password: newPassword.value },
    })
    if (!data) return errorMessage(error)
    replaceTokens(data) // this device stays signed in; the others are signed out
    currentPassword.value = newPassword.value = repeatPassword.value = ''
    return null
  }, t('account.passwordChanged'))

const setPassword = () =>
  run('password', async () => {
    const problem = newPasswordError(newPassword.value, repeatPassword.value)
    if (problem) return t(problem.key, problem.params ?? {})
    const proof = await accountProof()
    if (!proof) return CANCELLED
    const { data, error } = await api.POST('/api/me/password/set/', { body: { ...proof, new_password: newPassword.value } })
    if (!data) return errorMessage(error)
    take(data)
    newPassword.value = repeatPassword.value = ''
    return null
  }, t('account.passwordSet'))
</script>

<template>
  <AppPage :title="$t('account.title')">
    <div class="screen">
      <h2 class="h5 m-0">{{ $t('account.methods.title') }}</h2>
      <div class="muted">{{ $t('account.methods.intro') }}</div>
      <div v-if="me.has_password">{{ $t('account.methods.password', { email: me.email || '…' }) }}</div>
      <div v-for="row in rows" :key="row.provider" class="d-flex align-items-center gap-2">
        <div class="flex-grow-1">{{ row.linked ? $t('account.methods.linkedRow', { provider: NAMES[row.provider] }) : NAMES[row.provider] }}</div>
        <AppButton v-if="row.canLink" secondary :busy="sections.methods.value.busy" @click="link(row.provider)">{{ $t('account.methods.link') }}</AppButton>
        <AppButton v-if="row.canRemove" secondary :busy="sections.methods.value.busy" @click="remove(row.provider)">{{ $t('account.methods.remove') }}</AppButton>
      </div>
      <div v-if="!me.has_password && proofHint" class="muted">{{ proofHint }}</div>
      <div v-if="cannotProve" class="muted">{{ $t('account.methods.noProofHere') }}</div>
      <ErrorText :message="sections.methods.value.error" />
      <div v-if="sections.methods.value.done" class="fw-semibold">{{ sections.methods.value.done }}</div>

      <h2 class="h5 mt-3 mb-0">{{ $t('account.email') }}</h2>
      <div class="muted">{{ $t('account.signInWith', { email: me.email || '…' }) }}</div>
      <template v-if="me.pending_email">
        <div>{{ $t('account.codeSentTo', { email: me.pending_email }) }}</div>
        <FormField v-model="emailCode" :label="$t('account.code')" autocomplete="one-time-code" @enter="confirmEmail" />
        <AppButton :busy="sections.email.value.busy" @click="confirmEmail">{{ $t('account.confirmEmail') }}</AppButton>
      </template>
      <FormField v-model="newEmail" :label="$t('account.newEmail')" type="email" inputmode="email" autocomplete="email" @enter="changeEmail" />
      <div v-if="!me.has_password && proofHint" class="muted">{{ proofHint }}</div>
      <ErrorText :message="sections.email.value.error" />
      <div v-if="sections.email.value.done" class="fw-semibold">{{ sections.email.value.done }}</div>
      <AppButton v-if="!cannotProve" :busy="sections.email.value.busy" @click="changeEmail">{{ $t('account.changeEmail') }}</AppButton>

      <h2 class="h5 mt-3 mb-0">{{ $t('account.password') }}</h2>
      <template v-if="me.has_password">
        <FormField v-model="currentPassword" :label="$t('account.current')" type="password" autocomplete="current-password" />
        <FormField v-model="newPassword" :label="$t('account.new')" type="password" autocomplete="new-password" />
        <FormField v-model="repeatPassword" :label="$t('account.repeat')" type="password" autocomplete="new-password" @enter="changePassword" />
        <ErrorText :message="sections.password.value.error" />
        <div v-if="sections.password.value.done" class="fw-semibold">{{ sections.password.value.done }}</div>
        <AppButton :busy="sections.password.value.busy" @click="changePassword">{{ $t('account.changePassword') }}</AppButton>
      </template>
      <template v-else>
        <div class="muted">{{ $t('account.setPasswordIntro', { email: me.email || '…' }) }}</div>
        <div v-if="isRelayAddress(me.email)" class="muted">{{ $t('account.relayHint') }}</div>
        <FormField v-model="newPassword" :label="$t('account.new')" type="password" autocomplete="new-password" />
        <FormField v-model="repeatPassword" :label="$t('account.repeat')" type="password" autocomplete="new-password" @enter="setPassword" />
        <div v-if="proofHint" class="muted">{{ proofHint }}</div>
        <ErrorText :message="sections.password.value.error" />
        <div v-if="sections.password.value.done" class="fw-semibold">{{ sections.password.value.done }}</div>
        <AppButton v-if="!cannotProve" :busy="sections.password.value.busy" @click="setPassword">{{ $t('account.setPassword') }}</AppButton>
      </template>
    </div>
  </AppPage>
</template>
