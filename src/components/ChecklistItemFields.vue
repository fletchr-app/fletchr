<script setup lang="ts">
import { IonButton, IonSelect, IonSelectOption } from '@ionic/vue'

import FormField from '@/components/FormField.vue'
import { type EditorItem, KINDS, PROFILE_FIELDS } from '@/lib/checklist'

// The fields of one checklist item in the template editor (phone and browser).
// `wide` (browser): item and kind side by side.
defineProps<{ first: boolean; last: boolean; selectInterface: 'action-sheet' | 'popover'; wide?: boolean }>()
const item = defineModel<EditorItem>({ required: true })
defineEmits<{ up: []; down: []; remove: []; enter: [] }>()
</script>

<template>
  <div class="gap-2 checklist-item" :class="wide ? 'wide' : 'd-flex flex-column'">
    <FormField v-model="item.title" class="item-title" :label="$t('checklist.itemTitle')" capitalize="sentences" @enter="$emit('enter')" />
    <IonSelect v-model="item.kind" class="item-kind" :label="$t('checklist.kind')" label-placement="stacked" fill="outline" :interface="selectInterface" :cancel-text="$t('common.cancel')">
      <IonSelectOption v-for="k in [...KINDS, 'profile']" :key="k" :value="k">{{ $t(`checklist.kinds.${k}`) }}</IonSelectOption>
    </IonSelect>
    <FormField v-if="item.kind === 'choice'" v-model="item.options" :label="$t('checklist.options')" :placeholder="$t('checklist.optionsHint')" />
    <IonSelect v-if="item.kind === 'profile'" v-model="item.field" :label="$t('checklist.field')" label-placement="stacked" fill="outline" :interface="selectInterface" :cancel-text="$t('common.cancel')">
      <IonSelectOption v-for="f in PROFILE_FIELDS" :key="f" :value="f">{{ $t(`checklist.fields.${f}`) }}</IonSelectOption>
    </IonSelect>
    <FormField v-model="item.description" :label="$t('checklist.itemDescription')" capitalize="sentences" multiline />
    <div class="d-flex gap-2">
      <IonButton fill="clear" size="small" class="m-0" :disabled="first" @click="$emit('up')">{{ $t('evaluations.up') }}</IonButton>
      <IonButton fill="clear" size="small" class="m-0" :disabled="last" @click="$emit('down')">{{ $t('evaluations.down') }}</IonButton>
      <IonButton fill="clear" size="small" class="m-0" color="danger" @click="$emit('remove')">{{ $t('checklist.removeItem') }}</IonButton>
    </div>
  </div>
</template>

<style scoped>
.checklist-item {
  padding-bottom: 12px;
  border-bottom: 1px solid color-mix(in srgb, currentcolor 15%, transparent);
}
.wide {
  display: grid;
  grid-template-columns: 2fr 1fr;
}
.wide > :not(.item-title):not(.item-kind) {
  grid-column: 1 / -1;
}
</style>
