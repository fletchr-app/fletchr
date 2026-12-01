<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { computed, nextTick, ref, useTemplateRef } from 'vue'

import FormField from '@/components/FormField.vue'
import { type FormDraft, type FormGroup, moved, newCriterionRow, newGroup } from '@/lib/evaluation'

// The evaluation form editor in the browser: groups on the left, the criteria of the chosen group on the right; Enter in a
// criterion adds the next one. It makes no API call: the page saves, discards and deletes. Errors go into the default slot,
// above the buttons. Imports nothing that pulls in Capacitor. (The phone keeps its own flat editor, EvaluationFormsView.)
defineProps<{ busy?: boolean }>()
const draft = defineModel<FormDraft>({ required: true })
defineEmits<{ save: []; discard: []; delete: [] }>()

const chosen = ref(0)
const group = computed<FormGroup | undefined>(() => draft.value.groups[Math.min(chosen.value, draft.value.groups.length - 1)])
const rowsBox = useTemplateRef<HTMLElement>('rowsBox')
const counted = (g: FormGroup) => g.rows.filter((r) => r.label.trim()).length

function moveGroup(i: number, to: number) {
  draft.value.groups = moved(draft.value.groups, i, to)
  if (chosen.value === i) chosen.value = Math.max(0, Math.min(to, draft.value.groups.length - 1))
}
function removeGroup(i: number) {
  draft.value.groups.splice(i, 1)
  if (draft.value.groups.length === 0) draft.value.groups.push(newGroup())
  chosen.value = Math.max(0, Math.min(chosen.value, draft.value.groups.length - 1))
}
function addGroup() {
  draft.value.groups.push(newGroup())
  chosen.value = draft.value.groups.length - 1
}
const moveRow = (g: FormGroup, i: number, to: number) => (g.rows = moved(g.rows, i, to))

async function addRowAt(g: FormGroup, i: number) {
  g.rows.splice(i, 0, newCriterionRow())
  await nextTick()
  const labels = rowsBox.value?.querySelectorAll<HTMLIonInputElement>('ion-input.criterion-label')
  await labels?.[i]?.setFocus().catch(() => {})
}
</script>

<template>
  <div class="form-columns">
    <div class="d-flex flex-column gap-3">
      <FormField v-model="draft.name" :label="$t('evaluations.formName')" capitalize="sentences" />
      <div class="d-flex flex-column gap-1" role="tablist" :aria-label="$t('evaluations.groups')">
        <button
          v-for="(g, gi) in draft.groups"
          :key="g.ref"
          type="button"
          role="tab"
          class="group-tab"
          :class="{ active: group === g }"
          :aria-selected="group === g"
          @click="chosen = gi"
        >
          <span class="text-truncate">{{ g.title || $t('evaluations.untitledGroup', { n: gi + 1 }) }}</span>
          <span class="faint small">{{ counted(g) }}</span>
        </button>
      </div>
      <IonButton fill="outline" size="small" class="m-0" @click="addGroup">{{ $t('evaluations.addGroup') }}</IonButton>
      <slot />
      <div class="d-flex gap-2">
        <IonButton class="m-0" :disabled="busy" @click="$emit('save')">{{ $t('common.save') }}</IonButton>
        <IonButton class="m-0" fill="outline" @click="$emit('discard')">{{ $t('checklist.discard') }}</IonButton>
      </div>
      <IonButton v-if="draft.id !== null" fill="clear" color="danger" size="small" class="m-0 align-self-start" @click="$emit('delete')">{{ $t('evaluations.deleteForm') }}</IonButton>
    </div>

    <div v-if="group" ref="rowsBox" class="d-flex flex-column gap-3">
      <div class="d-flex flex-column gap-2 group-box">
        <FormField v-model="group.title" :label="$t('evaluations.group')" capitalize="sentences" />
        <div class="d-flex gap-2">
          <IonButton fill="clear" size="small" class="m-0" :disabled="chosen === 0" @click="moveGroup(chosen, chosen - 1)">{{ $t('evaluations.groupUp') }}</IonButton>
          <IonButton fill="clear" size="small" class="m-0" :disabled="chosen >= draft.groups.length - 1" @click="moveGroup(chosen, chosen + 1)">{{ $t('evaluations.groupDown') }}</IonButton>
          <IonButton fill="clear" size="small" class="m-0" color="danger" @click="removeGroup(chosen)">{{ $t('evaluations.removeGroup') }}</IonButton>
        </div>
      </div>
      <div v-for="(r, ri) in group.rows" :key="r.key ?? `new-${group.ref}-${ri}`" class="criterion">
        <FormField v-model="r.label" class="criterion-label" :label="$t('evaluations.criterion')" capitalize="sentences" @enter="addRowAt(group, ri + 1)" />
        <FormField v-model="r.description" :label="$t('evaluations.description')" capitalize="sentences" />
        <FormField v-model="r.low" :label="$t('evaluations.low')" capitalize="sentences" />
        <FormField v-model="r.high" :label="$t('evaluations.high')" capitalize="sentences" />
        <div class="d-flex gap-2 full">
          <IonButton fill="clear" size="small" class="m-0" :disabled="ri === 0" @click="moveRow(group, ri, ri - 1)">{{ $t('evaluations.up') }}</IonButton>
          <IonButton fill="clear" size="small" class="m-0" :disabled="ri === group.rows.length - 1" @click="moveRow(group, ri, ri + 1)">{{ $t('evaluations.down') }}</IonButton>
          <IonButton fill="clear" size="small" class="m-0" color="danger" @click="group.rows.splice(ri, 1)">{{ $t('evaluations.removeCriterion') }}</IonButton>
        </div>
      </div>
      <IonButton fill="outline" size="small" class="m-0 align-self-start" @click="addRowAt(group, group.rows.length)">{{ $t('evaluations.addCriterion') }}</IonButton>
      <div class="faint small">{{ $t('evaluations.enterHint') }}</div>
    </div>
  </div>
</template>

<style scoped>
.form-columns {
  display: grid;
  grid-template-columns: minmax(260px, 1fr) 2fr;
  gap: 28px;
  align-items: start;
}
/* Name, groups and the buttons stay in view while a long group scrolls. */
.form-columns > :first-child {
  position: sticky;
  top: 16px;
}
.group-box {
  padding: 12px;
  border: 1px solid color-mix(in srgb, currentcolor 20%, transparent);
  border-radius: 12px;
}
.criterion {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding-bottom: 12px;
  border-bottom: 1px solid color-mix(in srgb, currentcolor 15%, transparent);
}
.criterion .full {
  grid-column: 1 / -1;
}
.group-tab {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border: 0;
  border-radius: 6px;
  background: none;
  color: inherit;
  text-align: left;
  font: inherit;
}
.group-tab:hover {
  background: rgba(var(--ion-color-primary-rgb), 0.08);
}
.group-tab.active {
  background: rgba(var(--ion-color-primary-rgb), 0.14);
  font-weight: 600;
}
</style>
