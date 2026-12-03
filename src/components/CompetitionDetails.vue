<script setup lang="ts">
import { IonButton, IonChip, IonIcon, IonSelect, IonSelectOption } from '@ionic/vue'
import { arrowUp, close, trash } from 'ionicons/icons'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import ChipGroup from '@/components/ChipGroup.vue'
import ClubPicker from '@/components/ClubPicker.vue'
import FormField from '@/components/FormField.vue'
import type { DetailsForm, EditRow } from '@/lib/archer-details'
import { choiceOrder, doubled, findAssociation, NEEDS_WORDS } from '@/lib/associations'
import { clubPlace, suggestion, type Club, type ClubApi } from '@/lib/clubs'

// The details for competitions (#228): memberships (club, association, licence number; the club from #229), gender, bow types. The draw length
// is part of the same form model but stands with hand and eye, so the screens place it themselves.
// Used by the archer for themselves (Profile), by a coach for an archer without an account (ArcherDetailsView) and in the browser
// (no composables with Capacitor here; the club list comes in as `clubs`).
defineProps<{ hint: string; clubs: ClubApi }>()
const model = defineModel<DetailsForm>({ required: true })
const { t, locale } = useI18n()

const BOW_TYPES = ['recurve', 'compound', 'barebow', 'longbow', 'traditional']
const GENDERS = computed(() => [
  { value: '' as const, label: t('competition.notGiven') },
  { value: 'female' as const, label: t('competition.female') },
  { value: 'male' as const, label: t('competition.male') },
])
const choices = computed(() => choiceOrder(locale.value))
const twice = computed(() => doubled(model.value.affiliations).length > 0)

function shortName(key: string): string {
  if (NEEDS_WORDS.includes(key)) return t(`competition.assoc.${key}`)
  return findAssociation(key)?.short ?? key
}

function optionLabel(key: string): string {
  const a = findAssociation(key)
  if (!a || NEEDS_WORDS.includes(key)) return shortName(key)
  return a.name && a.name !== a.short ? `${a.short} (${a.name})` : a.short
}

function addRow() {
  model.value.affiliations.push({ association: '', club: null, licence_number: '' })
}

// The row whose club is being chosen, or null.
const picking = ref<number | null>(null)

function pickClub(club: Club) {
  const row = picking.value === null ? undefined : model.value.affiliations[picking.value]
  picking.value = null
  if (!row) return
  row.club = club
  const s = suggestion(club, row.association)
  row.association = s.association
  row.choices = s.choices
}

function clearClub(row: EditRow) {
  row.club = null
  row.choices = []
}

function takeChoice(row: EditRow, key: string) {
  row.association = key
  row.choices = []
}

function removeRow(i: number) {
  model.value.affiliations.splice(i, 1)
}

function moveUp(i: number) {
  const rows = model.value.affiliations
  ;[rows[i - 1], rows[i]] = [rows[i], rows[i - 1]]
}

function toggleBow(type: string) {
  const list = model.value.bow_types
  model.value.bow_types = list.includes(type) ? list.filter((x) => x !== type) : BOW_TYPES.filter((x) => x === type || list.includes(x))
}

const stillFits = (row: EditRow) => !!row.was && row.was !== row.association && !!row.licence_number.trim()
</script>

<template>
  <div class="d-flex flex-column gap-3">
    <h2 class="h6 m-0">{{ $t('competition.title') }}</h2>
    <div class="faint">{{ hint }}</div>

    <div class="fw-semibold">{{ $t('competition.associations') }}</div>
    <div v-for="(row, i) in model.affiliations" :key="i" class="affiliation d-flex flex-column gap-2">
      <div class="d-flex align-items-center gap-1">
        <button type="button" class="club-field" @click="picking = i">
          <span class="club-label">{{ $t('clubs.club') }}</span>
          <span v-if="row.club">
            {{ row.club.name }} <span class="muted">· {{ clubPlace(row.club, locale) }}</span>
            <span v-if="!row.club.confirmed && row.club.mine" class="faint"> · {{ $t('clubs.unconfirmed') }}</span>
          </span>
          <span v-else class="muted">{{ $t('clubs.choose') }}</span>
        </button>
        <IonButton v-if="row.club" class="row-button" fill="clear" color="medium" :aria-label="$t('clubs.remove')" @click="clearClub(row)"><IonIcon slot="icon-only" :icon="close" /></IonButton>
      </div>
      <div class="d-flex align-items-center gap-1">
        <IonSelect
          v-model="row.association"
          class="row-select"
          :label="$t('competition.association')"
          label-placement="stacked"
          fill="outline"
          interface="action-sheet"
          :selected-text="row.association ? shortName(row.association) : undefined"
          :placeholder="$t('competition.choose')"
          :cancel-text="$t('common.cancel')"
        >
          <IonSelectOption v-for="a in choices" :key="a.key" :value="a.key">{{ optionLabel(a.key) }}</IonSelectOption>
        </IonSelect>
        <IonButton v-if="i > 0" class="row-button" fill="clear" :aria-label="$t('competition.moveUp')" @click="moveUp(i)"><IonIcon slot="icon-only" :icon="arrowUp" /></IonButton>
        <IonButton class="row-button" fill="clear" color="medium" :aria-label="$t('competition.remove')" @click="removeRow(i)"><IonIcon slot="icon-only" :icon="trash" /></IonButton>
      </div>
      <div v-if="row.choices?.length" class="d-flex flex-wrap align-items-center gap-1">
        <span class="faint">{{ $t('clubs.pickAssociation') }}</span>
        <IonChip v-for="key in row.choices" :key="key" class="m-0" outline @click="takeChoice(row, key)">{{ shortName(key) }}</IonChip>
      </div>
      <FormField v-model="row.licence_number" :label="$t('competition.licence')" :maxlength="30" />
      <div class="faint">{{ stillFits(row) ? $t('competition.licenceStillFits') : $t('competition.licenceHint') }}</div>
    </div>
    <div v-if="twice" class="text-danger">{{ $t('competition.doubled') }}</div>
    <IonButton fill="outline" size="small" class="align-self-start m-0" @click="addRow">
      {{ model.affiliations.length ? $t('competition.addAnother') : $t('competition.addAssociation') }}
    </IonButton>

    <ChipGroup v-model="model.gender" :label="$t('competition.gender')" :options="GENDERS" />

    <div>
      <div class="fw-semibold mb-1">{{ $t('competition.bowTypes') }}</div>
      <div class="d-flex flex-wrap gap-1">
        <IonChip
          v-for="type in BOW_TYPES"
          :key="type"
          class="m-0 chip"
          :outline="!model.bow_types.includes(type)"
          :class="{ selected: model.bow_types.includes(type) }"
          @click="toggleBow(type)"
        >
          {{ $t(`equipment.bowType.${type}`) }}
        </IonChip>
      </div>
    </div>

    <ClubPicker :open="picking !== null" :clubs="clubs" @close="picking = null" @pick="pickClub" />
  </div>
</template>

<style scoped>
.row-select {
  flex: 1 1 auto;
  min-width: 0;
}
.affiliation .row-button {
  /* main.css stretches buttons in a d-flex row (flex: 1 1 0); these keep their size */
  flex: 0 0 auto;
}
.club-field {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  text-align: left;
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--ion-color-step-300, #b3b3b3);
  border-radius: 4px;
  background: transparent;
  color: inherit;
  font: inherit;
}
.club-label {
  font-size: 0.75rem;
  opacity: 0.8;
}
.affiliation {
  border-left: 3px solid var(--ion-color-step-200, #ccc);
  padding-left: 0.5rem;
}
</style>
