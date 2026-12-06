<script setup lang="ts">
import { alertController, IonButton } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import ErrorText from '@/components/ErrorText.vue'
import SectionLink from '@/components/SectionLink.vue'
import { useAuth } from '@/composables/useAuth'
import { classLine, seasonKey } from '@/lib/archer-class'
import type { Details } from '@/lib/archer-details'
import { errorMessage } from '@/lib/errors'
import { findAssociation, NEEDS_WORDS, type AffiliationRow, type RowClub } from '@/lib/associations'
import { clubLabel } from '@/lib/clubs'

// The details for competitions on the profile (#228): memberships (club, association, licence number), gender, bow types. Only
// for the person and their coaches; the server sends null to anyone else. They still see the clubs (#229, by the profile's
// visibility), as one line. The draw length is in the line under the picture.
// The class for the season (#230) is calculated by the server; a coach of the archer (`classTeam`) sets another one for this season.
const props = defineProps<{ details: Details | null; own: boolean; to?: string; clubs?: RowClub[]; archer?: number | null; classTeam?: number }>()
const emit = defineEmits<{ classChanged: [] }>()
const { t, locale } = useI18n()
const { api } = useAuth()

const empty = computed(
  () => !props.details || (!props.details.affiliations.length && !props.details.bow_types.length && !props.details.gender && !props.details.archer_class),
)
const cls = computed(() => props.details?.archer_class ?? null)
const canChange = computed(() => !props.own && props.classTeam !== undefined && props.archer != null)
const classError = ref<string | null>(null)

// The classes of the archer's table as a choice, the current one ticked; "Back to the suggestion" while a coach's class is set.
async function changeClass() {
  if (!canChange.value) return
  classError.value = null
  const path = { params: { path: { team_id: props.classTeam!, user_id: props.archer! } } }
  const send = async (run: () => Promise<{ error?: unknown; response: Response }>) => {
    try {
      const { error, response } = await run()
      if (response.ok) emit('classChanged')
      else classError.value = errorMessage(error)
    } catch {
      classError.value = t('common.serverNotReachable')
    }
  }
  let choices
  try {
    const { data, error } = await api.GET('/api/teams/{team_id}/members/{user_id}/class/', path)
    if (!data) {
      classError.value = errorMessage(error)
      return
    }
    choices = data
  } catch {
    classError.value = t('common.serverNotReachable')
    return
  }
  const current = choices.archer_class
  const alert = await alertController.create({
    header: t('archerClass.change'),
    message: t('archerClass.changeHint'),
    inputs: choices.classes.map((c) => ({
      type: 'radio' as const,
      label: c.key === current?.suggested_key ? t('archerClass.suggested', { name: c.name }) : c.name,
      value: c.key,
      checked: c.key === current?.key,
    })),
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      ...(current?.overridden
        ? [{ text: t('archerClass.backToSuggestion'), handler: () => void send(() => api.DELETE('/api/teams/{team_id}/members/{user_id}/class/', path)) }]
        : []),
      {
        text: t('common.save'),
        handler: (key: string | undefined) => {
          if (key && (key !== current?.key || !current?.overridden))
            void send(() => api.PUT('/api/teams/{team_id}/members/{user_id}/class/', { ...path, body: { class_key: key } }))
        },
      },
    ],
  })
  await alert.present()
}

function association(key: string): string {
  if (NEEDS_WORDS.includes(key)) return t(`competition.assoc.${key}`)
  const a = findAssociation(key)
  return a ? (a.name && a.name !== a.short ? `${a.short} (${a.name})` : a.short) : key
}

// With a club the row would get long; the association then goes by its short name ("Niedersachsen", "DFBV").
function shortName(key: string): string {
  if (NEEDS_WORDS.includes(key)) return t(`competition.assoc.${key}`)
  return findAssociation(key)?.short ?? key
}

function rowText(row: AffiliationRow): string {
  if (!row.club) return row.association ? association(row.association) : ''
  return [clubLabel(row.club, locale.value), row.association ? shortName(row.association) : ''].filter(Boolean).join(' · ')
}

const clubLine = computed(() => (props.clubs ?? []).map((c) => clubLabel(c, locale.value)).join('; '))
</script>

<template>
  <div v-if="!details && clubLine" class="d-flex gap-1">
    <span class="muted">{{ $t('clubs.clubs', (clubs ?? []).length) }}:</span> <span>{{ clubLine }}</span>
  </div>
  <div v-else-if="details && (!empty || to || canChange)" class="d-flex flex-column gap-1">
    <div class="d-flex align-items-center justify-content-between">
      <h2 class="h5 m-0">{{ $t('competition.title') }}</h2>
      <SectionLink :to="to" />
    </div>
    <div v-if="empty" class="muted">{{ own ? $t('competition.noneOwn') : $t('competition.none') }}</div>
    <template v-else>
      <div v-for="(row, i) in details.affiliations" :key="i">
        {{ rowText(row) }}<span v-if="row.licence_number" class="muted"> · {{ $t('competition.licence') }} {{ row.licence_number }}</span>
      </div>
      <div v-if="details.bow_types.length || details.gender" class="muted">
        {{ [details.gender ? $t(`competition.${details.gender}`) : '', ...details.bow_types.map((b) => $t(`equipment.bowType.${b}`))].filter(Boolean).join(' · ') }}
      </div>
    </template>
    <div v-if="cls || canChange" class="d-flex align-items-center justify-content-between gap-2">
      <div>
        <template v-if="cls">
          <span class="muted">{{ $t('archerClass.label') }} ({{ $t(seasonKey(cls), { year: cls.season }) }}):</span> {{ classLine(cls) }}
          <div v-if="cls.overridden" class="faint">{{ cls.set_by ? $t('archerClass.setBy', { name: cls.set_by }) : $t('archerClass.set') }}</div>
        </template>
        <span v-else class="muted">{{ $t('archerClass.none') }}</span>
      </div>
      <IonButton v-if="canChange" fill="clear" size="small" @click="changeClass">{{ $t('archerClass.changeShort') }}</IonButton>
    </div>
    <ErrorText :message="classError" />
    <div class="faint">{{ own ? $t('competition.hintOwn') : $t('competition.hintCoach') }}</div>
  </div>
</template>
