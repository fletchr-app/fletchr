<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import ChipGroup from '@/components/ChipGroup.vue'
import CompetitionDetails from '@/components/CompetitionDetails.vue'
import ErrorText from '@/components/ErrorText.vue'
import FormField from '@/components/FormField.vue'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { useUnits } from '@/composables/useUnits'
import { emptyForm, toBody, toForm, type Details } from '@/lib/archer-details'
import { findAssociation, NEEDS_WORDS } from '@/lib/associations'
import { errorMessage } from '@/lib/errors'
import { drawLengthField, drawLengthUnit } from '@/lib/units'

// A coach fills in dominant hand and eye, the date of birth and the details for competitions of an archer who has no account.
// For an archer with an account the details for competitions are shown read only: the archer fills them in (Settings, Account).
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { api } = useAuth()
const { units } = useUnits()
const id = Number(route.params.id)

const hand = ref('')
const eye = ref('')
const birth = ref('')
const details = ref(emptyForm())
const error = ref<string | null>(null)
const busy = ref(false)
const HANDS = computed(() => [{ value: '', label: t('account.notSet') }, { value: 'right', label: t('account.right') }, { value: 'left', label: t('account.left') }])

const info = useRemote(async () => {
  const data = (await api.GET('/api/archers/{user_id}/', { params: { path: { user_id: id } } })).data ?? null
  if (data) {
    hand.value = data.dominant_hand
    eye.value = data.dominant_eye
    birth.value = data.date_of_birth ?? ''
    if (data.details) details.value = toForm(data.details as Details, units.value)
  }
  return data
})

const shown = computed(() => (info.data.value?.details as Details | null | undefined) ?? null)
const nothing = computed(() => {
  const d = shown.value
  return !d || (!d.affiliations.length && !d.bow_types.length && !d.gender && !d.draw_length)
})

function associationName(key: string): string {
  if (NEEDS_WORDS.includes(key)) return t(`competition.assoc.${key}`)
  const a = findAssociation(key)
  return a ? (a.name && a.name !== a.short ? `${a.short} (${a.name})` : a.short) : key
}

async function save() {
  const teamId = info.data.value?.team_id
  if (!teamId) return
  error.value = null
  const sent = toBody(details.value, units.value)
  if ('problem' in sent) {
    error.value = t(sent.problem)
    return
  }
  busy.value = true
  try {
    const { data, error: failure } = await api.PATCH('/api/teams/{team_id}/archers/{user_id}/', {
      params: { path: { team_id: teamId, user_id: id } },
      body: { dominant_hand: hand.value as '' | 'right' | 'left', dominant_eye: eye.value as '' | 'right' | 'left', date_of_birth: birth.value || null, ...sent.body },
    })
    if (data) router.back()
    else error.value = errorMessage(failure)
  } catch {
    error.value = t('common.serverNotReachable')
  }
  busy.value = false
}
</script>

<template>
  <AppPage :title="$t('archer.detailsTitle')">
    <div class="screen">
      <ErrorText :message="info.error.value" />
      <div v-if="info.loading.value">{{ $t('common.loading') }}</div>
      <template v-else-if="info.data.value?.managed">
        <h2 class="h5 m-0">{{ info.data.value.name }}</h2>
        <ChipGroup v-model="hand" :label="$t('account.hand')" :options="HANDS" />
        <ChipGroup v-model="eye" :label="$t('account.eye')" :options="HANDS" />
        <FormField v-model="birth" :label="$t('account.birth')" type="date" />
        <div class="faint">{{ $t('archer.birthHint') }}</div>
        <CompetitionDetails v-model="details" :units="units" :hint="$t('competition.hintCoach')" />
        <ErrorText :message="error" />
        <AppButton :busy="busy" @click="save">{{ $t('common.save') }}</AppButton>
      </template>
      <template v-else-if="info.data.value">
        <h2 class="h5 m-0">{{ info.data.value.name }}</h2>
        <h3 class="h6 m-0">{{ $t('competition.title') }}</h3>
        <div class="faint">{{ $t('competition.filledByArcher') }} {{ $t('competition.hintCoach') }}</div>
        <div v-if="nothing" class="muted">{{ $t('competition.none') }}</div>
        <dl v-else-if="shown" class="m-0">
          <template v-if="shown.affiliations.length">
            <dt>{{ $t('competition.associations') }}</dt>
            <dd v-for="(row, i) in shown.affiliations" :key="i">
              {{ associationName(row.association) }}<template v-if="row.licence_number">, {{ $t('competition.licence') }} {{ row.licence_number }}</template>
            </dd>
          </template>
          <template v-if="shown.gender">
            <dt>{{ $t('competition.gender') }}</dt>
            <dd>{{ $t(`competition.${shown.gender}`) }}</dd>
          </template>
          <template v-if="shown.bow_types.length">
            <dt>{{ $t('competition.bowTypes') }}</dt>
            <dd>{{ shown.bow_types.map((b) => $t(`equipment.bowType.${b}`)).join(', ') }}</dd>
          </template>
          <template v-if="shown.draw_length">
            <dt>{{ $t('competition.drawLengthShort') }}</dt>
            <dd>{{ drawLengthField(shown.draw_length, units) }} {{ drawLengthUnit(units) }}</dd>
          </template>
        </dl>
      </template>
    </div>
  </AppPage>
</template>
