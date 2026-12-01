<script setup lang="ts">
import { IonButton, IonSelect, IonSelectOption } from '@ionic/vue'
import { computed, nextTick, ref, useTemplateRef } from 'vue'

import AppButton from '@/components/AppButton.vue'
import ChecklistItemFields from '@/components/ChecklistItemFields.vue'
import FormField from '@/components/FormField.vue'
import { type EditorSection, moved, newItem, newSection, type TemplateDraft } from '@/lib/checklist'

// The checklist template editor, shared by the phone (one column, everything below each other) and the browser (`columns`:
// sections on the left, the items of the chosen section on the right; Enter in an item's title adds the next item). It makes
// no API call: the page saves, discards and deletes. Errors go into the default slot, above the buttons.
// Imports nothing that pulls in Capacitor (the browser bundle uses it).
// `badges`: the team's badges, to offer one when a list is complete; without them the choice is not shown (the draft keeps it).
const props = defineProps<{ columns?: boolean; busy?: boolean; badges?: { id: number; name: string }[] }>()
const draft = defineModel<TemplateDraft>({ required: true })
defineEmits<{ save: []; discard: []; delete: [] }>()

const selectInterface = computed(() => (props.columns ? 'popover' : 'action-sheet'))
const chosen = ref(0)
const section = computed<EditorSection | undefined>(() => draft.value.sections[Math.min(chosen.value, draft.value.sections.length - 1)])
const itemsBox = useTemplateRef<HTMLElement>('itemsBox')

const moveSection = (i: number, to: number) => {
  draft.value.sections = moved(draft.value.sections, i, to)
  if (chosen.value === i) chosen.value = Math.max(0, Math.min(to, draft.value.sections.length - 1))
}
const moveItem = (s: EditorSection, i: number, to: number) => (s.items = moved(s.items, i, to))
function removeSection(i: number) {
  draft.value.sections.splice(i, 1)
  chosen.value = Math.max(0, Math.min(chosen.value, draft.value.sections.length - 1))
}
function addSection() {
  draft.value.sections.push(newSection())
  if (props.columns) chosen.value = draft.value.sections.length - 1
}

/** Browser: a new item right after this one, with the cursor in its title. */
async function addItemAfter(s: EditorSection, i: number) {
  if (!props.columns) return
  s.items.splice(i + 1, 0, newItem())
  await focusItem(i + 1)
}
async function addItemAtEnd(s: EditorSection) {
  s.items.push(newItem())
  await focusItem(s.items.length - 1)
}
async function focusItem(i: number) {
  await nextTick()
  const titles = itemsBox.value?.querySelectorAll<HTMLIonInputElement>('ion-input.item-title')
  await titles?.[i]?.setFocus().catch(() => {})
}
</script>

<template>
  <div v-if="!columns" class="checklist-stack">
    <FormField v-model="draft.name" :label="$t('checklist.name')" capitalize="sentences" />
    <FormField v-model="draft.description" :label="$t('checklist.description')" capitalize="sentences" multiline />
    <IonSelect
      v-if="badges?.length"
      v-model="draft.badge"
      :label="$t('checklist.badge')"
      label-placement="stacked"
      fill="outline"
      :interface="selectInterface"
      :cancel-text="$t('common.cancel')"
    >
      <IonSelectOption :value="null">{{ $t('checklist.noBadge') }}</IonSelectOption>
      <IonSelectOption v-for="b in badges" :key="b.id" :value="b.id">{{ b.name }}</IonSelectOption>
    </IonSelect>
    <div v-for="(s, si) in draft.sections" :key="s.key ?? `new-${si}`" class="d-flex flex-column gap-2 checklist-section">
      <FormField v-model="s.title" :label="$t('checklist.sectionTitle')" capitalize="sentences" />
      <FormField v-model="s.text" :label="$t('checklist.sectionText')" capitalize="sentences" multiline />
      <ChecklistItemFields
        v-for="(item, ii) in s.items"
        :key="item.key ?? `new-${si}-${ii}`"
        v-model="s.items[ii]!"
        :first="ii === 0"
        :last="ii === s.items.length - 1"
        :select-interface="selectInterface"
        @up="moveItem(s, ii, ii - 1)"
        @down="moveItem(s, ii, ii + 1)"
        @remove="s.items.splice(ii, 1)"
      />
      <IonButton fill="outline" size="small" @click="s.items.push(newItem())">{{ $t('checklist.addItem') }}</IonButton>
      <div class="d-flex gap-2">
        <IonButton fill="clear" size="small" class="m-0" :disabled="si === 0" @click="moveSection(si, si - 1)">{{ $t('checklist.sectionUp') }}</IonButton>
        <IonButton fill="clear" size="small" class="m-0" :disabled="si === draft.sections.length - 1" @click="moveSection(si, si + 1)">{{ $t('checklist.sectionDown') }}</IonButton>
        <IonButton fill="clear" size="small" class="m-0" color="danger" @click="removeSection(si)">{{ $t('checklist.removeSection') }}</IonButton>
      </div>
    </div>
    <AppButton secondary @click="addSection">{{ $t('checklist.addSection') }}</AppButton>
    <slot />
    <AppButton :busy="busy" @click="$emit('save')">{{ $t('common.save') }}</AppButton>
    <AppButton secondary @click="$emit('discard')">{{ $t('common.cancel') }}</AppButton>
    <AppButton v-if="draft.id !== null" secondary @click="$emit('delete')">{{ $t('checklist.deleteTemplate') }}</AppButton>
  </div>

  <div v-else class="checklist-columns">
    <div class="d-flex flex-column gap-3">
      <FormField v-model="draft.name" :label="$t('checklist.name')" capitalize="sentences" />
      <FormField v-model="draft.description" :label="$t('checklist.description')" capitalize="sentences" multiline />
      <IonSelect
        v-if="badges?.length"
        v-model="draft.badge"
        :label="$t('checklist.badge')"
        label-placement="stacked"
        fill="outline"
        :interface="selectInterface"
        :cancel-text="$t('common.cancel')"
      >
        <IonSelectOption :value="null">{{ $t('checklist.noBadge') }}</IonSelectOption>
        <IonSelectOption v-for="b in badges" :key="b.id" :value="b.id">{{ b.name }}</IonSelectOption>
      </IonSelect>
      <div class="d-flex flex-column gap-1" role="tablist" :aria-label="$t('checklist.sections')">
        <button
          v-for="(s, si) in draft.sections"
          :key="s.key ?? `new-${si}`"
          type="button"
          role="tab"
          class="checklist-section-tab"
          :class="{ active: section === s }"
          :aria-selected="section === s"
          @click="chosen = si"
        >
          <span class="text-truncate">{{ s.title || $t('checklist.untitledSection', { n: si + 1 }) }}</span>
          <span class="faint small">{{ s.items.filter((i) => i.title.trim()).length }}</span>
        </button>
      </div>
      <IonButton fill="outline" size="small" class="m-0" @click="addSection">{{ $t('checklist.addSection') }}</IonButton>
      <slot />
      <div class="d-flex gap-2">
        <IonButton class="m-0" :disabled="busy" @click="$emit('save')">{{ $t('common.save') }}</IonButton>
        <IonButton class="m-0" fill="outline" @click="$emit('discard')">{{ $t('checklist.discard') }}</IonButton>
      </div>
      <IonButton v-if="draft.id !== null" fill="clear" color="danger" size="small" class="m-0 align-self-start" @click="$emit('delete')">{{ $t('checklist.deleteTemplate') }}</IonButton>
    </div>

    <div v-if="section" ref="itemsBox" class="d-flex flex-column gap-3">
      <div class="d-flex flex-column gap-2 checklist-section">
        <FormField v-model="section.title" :label="$t('checklist.sectionTitle')" capitalize="sentences" />
        <FormField v-model="section.text" :label="$t('checklist.sectionText')" capitalize="sentences" multiline />
        <div class="d-flex gap-2">
          <IonButton fill="clear" size="small" class="m-0" :disabled="chosen === 0" @click="moveSection(chosen, chosen - 1)">{{ $t('checklist.sectionUp') }}</IonButton>
          <IonButton fill="clear" size="small" class="m-0" :disabled="chosen >= draft.sections.length - 1" @click="moveSection(chosen, chosen + 1)">{{ $t('checklist.sectionDown') }}</IonButton>
          <IonButton fill="clear" size="small" class="m-0" color="danger" @click="removeSection(chosen)">{{ $t('checklist.removeSection') }}</IonButton>
        </div>
      </div>
      <ChecklistItemFields
        v-for="(item, ii) in section.items"
        :key="item.key ?? `new-${chosen}-${ii}`"
        v-model="section.items[ii]!"
        :first="ii === 0"
        :last="ii === section.items.length - 1"
        :select-interface="selectInterface"
        wide
        @up="moveItem(section, ii, ii - 1)"
        @down="moveItem(section, ii, ii + 1)"
        @remove="section.items.splice(ii, 1)"
        @enter="addItemAfter(section, ii)"
      />
      <IonButton fill="outline" size="small" class="m-0 align-self-start" @click="addItemAtEnd(section)">{{ $t('checklist.addItem') }}</IonButton>
      <div class="faint small">{{ $t('checklist.enterHint') }}</div>
    </div>
  </div>
</template>

<style scoped>
/* The phone screen's spacing (.screen), so the view looks as before the editor moved here. */
.checklist-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.checklist-section {
  padding: 12px;
  border: 1px solid color-mix(in srgb, currentcolor 20%, transparent);
  border-radius: 12px;
}
.checklist-columns {
  display: grid;
  grid-template-columns: minmax(260px, 1fr) 2fr;
  gap: 28px;
  align-items: start;
}
/* Name, sections and the buttons stay in view while a long section scrolls. */
.checklist-columns > :first-child {
  position: sticky;
  top: 16px;
}
.checklist-section-tab {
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
.checklist-section-tab:hover {
  background: rgba(var(--ion-color-primary-rgb), 0.08);
}
.checklist-section-tab.active {
  background: rgba(var(--ion-color-primary-rgb), 0.14);
  font-weight: 600;
}
</style>
