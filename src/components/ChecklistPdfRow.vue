<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { useTemplateRef } from 'vue'

import { type ChecklistDocument, megabytes } from '@/lib/checklist'

// The club's PDF on a checklist (a beginners' booklet, a handout): its name and size, and opening it. With `editable` (the
// template editor) also upload, replace and remove; those take effect at once, apart from saving the template. The page
// makes the API calls and opens the file (a new tab in the browser, the phone's PDF viewer in the app), so this imports
// nothing that pulls in Capacitor. `link` (the browser): the name is a link to the file's signed `url` in a new tab, which no
// popup blocker stops; the page keeps the link fresh.
const props = defineProps<{ pdf: ChecklistDocument | null | undefined; editable?: boolean; saved?: boolean; busy?: boolean; link?: boolean }>()
const emit = defineEmits<{ pick: [file: File]; remove: []; open: [] }>()
const input = useTemplateRef<HTMLInputElement>('input')

function picked() {
  const file = input.value?.files?.[0]
  if (input.value) input.value.value = '' // the same file again is a new choice
  if (file) emit('pick', file)
}
const choose = () => !props.busy && input.value?.click()
</script>

<template>
  <div class="checklist-pdf d-flex flex-column gap-1">
    <div class="fw-semibold">{{ $t('checklist.pdf') }}</div>
    <template v-if="pdf">
      <a v-if="link" :href="pdf.url" target="_blank" rel="noopener" class="checklist-pdf-name">
        <span class="text-truncate">{{ pdf.name }}</span>
        <span class="faint small flex-none">{{ $t('checklist.pdfSize', { mb: $n(megabytes(pdf.size)) }) }}</span>
      </a>
      <button v-else type="button" class="checklist-pdf-name text-start" :disabled="busy" @click="emit('open')">
        <span class="text-truncate">{{ pdf.name }}</span>
        <span class="faint small flex-none">{{ $t('checklist.pdfSize', { mb: $n(megabytes(pdf.size)) }) }}</span>
      </button>
    </template>
    <div v-else-if="editable" class="faint small">{{ saved ? $t('checklist.pdfNone') : $t('checklist.pdfSaveFirst') }}</div>
    <div v-if="editable && saved" class="d-flex gap-2 flex-wrap">
      <IonButton fill="outline" size="small" class="m-0" :disabled="busy" @click="choose">{{ pdf ? $t('checklist.pdfReplace') : $t('checklist.pdfUpload') }}</IonButton>
      <IonButton v-if="pdf" fill="clear" size="small" color="danger" class="m-0" :disabled="busy" @click="emit('remove')">{{ $t('checklist.pdfRemove') }}</IonButton>
      <input ref="input" type="file" accept="application/pdf,.pdf" hidden @change="picked" />
    </div>
    <div v-if="editable && saved" class="faint small">{{ $t('checklist.pdfHint') }}</div>
  </div>
</template>

<style scoped>
.checklist-pdf-name {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border: 1px solid color-mix(in srgb, currentcolor 20%, transparent);
  border-radius: 8px;
  background: none;
  color: var(--ion-color-primary);
  font: inherit;
  text-decoration: none;
}
.flex-none {
  flex: none;
}
</style>
