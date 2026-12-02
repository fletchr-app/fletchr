<script setup lang="ts">
import { IonButton, IonChip, IonIcon, IonSelect, IonSelectOption } from '@ionic/vue'
import { arrowUp, close } from 'ionicons/icons'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import ChipGroup from '@/components/ChipGroup.vue'
import FormField from '@/components/FormField.vue'
import type { DetailsForm, EditRow } from '@/lib/archer-details'
import { choiceOrder, doubled, findAssociation, NEEDS_WORDS } from '@/lib/associations'
import { drawLengthUnit, parseDrawLength, type Units } from '@/lib/units'

// The details for competitions (#228): memberships of associations with the licence number, gender, bow types, draw length.
// Used by the archer for themselves (Profile) and by a coach for an archer without an account (ArcherDetailsView).
// No composables with Capacitor here: the coach tools in the browser use it too, with the units passed in.
const props = defineProps<{ hint: string; units: Units }>()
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
const drawInvalid = computed(() => Number.isNaN(parseDrawLength(model.value.drawLength, props.units)))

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
  model.value.affiliations.push({ association: '', licence_number: '' })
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
        <IonButton class="row-button" fill="clear" color="medium" :aria-label="$t('competition.remove')" @click="removeRow(i)"><IonIcon slot="icon-only" :icon="close" /></IonButton>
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

    <FormField v-model="model.drawLength" :label="$t('competition.drawLength', { unit: drawLengthUnit(props.units) })" inputmode="decimal" />
    <div v-if="drawInvalid" class="text-danger">{{ $t('competition.drawLengthInvalid') }}</div>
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
.affiliation {
  border-left: 3px solid var(--ion-color-step-200, #ccc);
  padding-left: 0.5rem;
}
</style>
