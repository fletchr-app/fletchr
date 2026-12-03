<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import SectionLink from '@/components/SectionLink.vue'
import type { Details } from '@/lib/archer-details'
import { findAssociation, NEEDS_WORDS, type AffiliationRow, type RowClub } from '@/lib/associations'
import { clubLabel } from '@/lib/clubs'

// The details for competitions on the profile (#228): memberships (club, association, licence number), gender, bow types. Only
// for the person and their coaches; the server sends null to anyone else. They still see the clubs (#229, by the profile's
// visibility), as one line. The draw length is in the line under the picture.
const props = defineProps<{ details: Details | null; own: boolean; to?: string; clubs?: RowClub[] }>()
const { t, locale } = useI18n()

const empty = computed(() => !props.details || (!props.details.affiliations.length && !props.details.bow_types.length && !props.details.gender))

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
  <div v-else-if="details && (!empty || to)" class="d-flex flex-column gap-1">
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
    <div class="faint">{{ own ? $t('competition.hintOwn') : $t('competition.hintCoach') }}</div>
  </div>
</template>
