<script setup lang="ts">
import { onIonViewWillEnter } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import AvatarEditor from '@/components/AvatarEditor.vue'
import ChipGroup from '@/components/ChipGroup.vue'
import CompetitionDetails from '@/components/CompetitionDetails.vue'
import ErrorText from '@/components/ErrorText.vue'
import FormField from '@/components/FormField.vue'
import { useAuth } from '@/composables/useAuth'
import { clubApi } from '@/lib/clubs'
import { useUnits } from '@/composables/useUnits'
import { emptyForm, suggestedBowTypes, toBody, toForm, type Details } from '@/lib/archer-details'
import { errorMessage } from '@/lib/errors'
import { drawLengthUnit } from '@/lib/units'

// Who you are as an archer: name, dominant hand and eye, date of birth, and the details for competitions (#228).
// Coaches of your teams see the name, hand, eye and age, and the details for competitions.
const { t } = useI18n()
const { api } = useAuth()
const clubs = clubApi(api)
const { units } = useUnits()

const name = ref('')
const hand = ref('')
const eye = ref('')
const birth = ref('')
const details = ref(emptyForm())
const avatarUrl = ref('')
const avatarAllowed = ref(true)
const busy = ref(false)
const error = ref<string | null>(null)
const done = ref(false)
const SIDES = computed(() => [{ value: '', label: t('account.notSet') }, { value: 'right', label: t('account.right') }, { value: 'left', label: t('account.left') }])

async function load() {
  try {
    const { data } = await api.GET('/api/me/')
    if (data) {
      name.value = data.profile.name ?? ''
      hand.value = data.profile.dominant_hand ?? ''
      eye.value = data.profile.dominant_eye ?? ''
      birth.value = data.profile.date_of_birth ?? ''
      avatarUrl.value = data.profile.avatar_url
      avatarAllowed.value = data.profile.avatar_allowed
      details.value = toForm(data.profile as Details, units.value)
      if (!details.value.bow_types.length) void suggestBows()
    }
  } catch {
    // Offline: the form stays empty.
  }
}

// Nothing chosen yet: the types of the active bows as a start; saved only with the profile.
async function suggestBows() {
  try {
    const { data } = await api.GET('/api/bows/')
    if (data && !details.value.bow_types.length) details.value.bow_types = suggestedBowTypes(data)
  } catch {
    // Offline: no suggestion.
  }
}

onIonViewWillEnter(() => {
  done.value = false
  return load()
})

async function save() {
  error.value = null
  done.value = false
  const sent = toBody(details.value, units.value)
  if ('problem' in sent) {
    error.value = t(sent.problem)
    return
  }
  busy.value = true
  try {
    const { data, error: failure } = await api.PATCH('/api/me/', {
      body: {
        profile: {
          name: name.value.trim(),
          dominant_hand: hand.value as '' | 'right' | 'left',
          dominant_eye: eye.value as '' | 'right' | 'left',
          date_of_birth: birth.value || null,
          ...sent.body,
        },
      },
    })
    if (data) {
      name.value = data.profile.name ?? ''
      details.value = toForm(data.profile as Details, units.value)
      done.value = true
    } else error.value = errorMessage(failure)
  } catch {
    error.value = t('common.serverNotReachable')
  }
  busy.value = false
}
</script>

<template>
  <AppPage :title="$t('profile.title')">
    <div class="screen">
      <AvatarEditor :name="name" :url="avatarUrl" :allowed="avatarAllowed" @changed="load" />
      <FormField v-model="name" :label="$t('account.name')" capitalize="words" autocomplete="name" />
      <ChipGroup v-model="hand" :label="$t('account.hand')" :options="SIDES" />
      <ChipGroup v-model="eye" :label="$t('account.eye')" :options="SIDES" />
      <FormField v-model="birth" :label="$t('account.birth')" type="date" />
      <div class="faint">{{ $t('account.birthHint') }}</div>
      <FormField v-model="details.drawLength" :label="$t('competition.drawLength', { unit: drawLengthUnit(units) })" inputmode="decimal" />
      <div class="faint">{{ $t('competition.drawLengthHint') }}</div>
      <CompetitionDetails v-model="details" :hint="$t('competition.hintOwn')" :clubs="clubs" />
      <ErrorText :message="error" />
      <div v-if="done" class="fw-semibold">{{ $t('account.saved') }}</div>
      <AppButton :busy="busy" @click="save">{{ $t('account.saveProfile') }}</AppButton>
    </div>
  </AppPage>
</template>
