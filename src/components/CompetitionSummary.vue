<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import SectionLink from '@/components/SectionLink.vue'
import type { Details } from '@/lib/archer-details'
import { findAssociation, NEEDS_WORDS } from '@/lib/associations'

// The details for competitions on the profile (#228): associations with the licence number, gender, bow types. Only for the person
// and their coaches; the server sends null to anyone else, and then nothing shows. The draw length is in the line under the picture.
const props = defineProps<{ details: Details | null; own: boolean; to?: string }>()
const { t } = useI18n()

const empty = computed(() => !props.details || (!props.details.affiliations.length && !props.details.bow_types.length && !props.details.gender))

function association(key: string): string {
  if (NEEDS_WORDS.includes(key)) return t(`competition.assoc.${key}`)
  const a = findAssociation(key)
  return a ? (a.name && a.name !== a.short ? `${a.short} (${a.name})` : a.short) : key
}
</script>

<template>
  <div v-if="details && (!empty || to)" class="d-flex flex-column gap-1">
    <div class="d-flex align-items-center justify-content-between">
      <h2 class="h5 m-0">{{ $t('competition.title') }}</h2>
      <SectionLink :to="to" />
    </div>
    <div v-if="empty" class="muted">{{ own ? $t('competition.noneOwn') : $t('competition.none') }}</div>
    <template v-else>
      <div v-for="(row, i) in details.affiliations" :key="i">
        {{ association(row.association) }}<span v-if="row.licence_number" class="muted"> · {{ $t('competition.licence') }} {{ row.licence_number }}</span>
      </div>
      <div v-if="details.bow_types.length || details.gender" class="muted">
        {{ [details.gender ? $t(`competition.${details.gender}`) : '', ...details.bow_types.map((b) => $t(`equipment.bowType.${b}`))].filter(Boolean).join(' · ') }}
      </div>
    </template>
    <div class="faint">{{ own ? $t('competition.hintOwn') : $t('competition.hintCoach') }}</div>
  </div>
</template>
