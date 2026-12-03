<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { NoteDraft } from './note-draft'

// Text and readers of a note, for a new one and for changing one. Further fields go into the slot.
const draft = defineModel<NoteDraft>({ required: true })
defineProps<{ label: string }>()
const { t } = useI18n()
</script>

<template>
  <label class="web-field">
    {{ label }}
    <textarea v-model="draft.body" rows="4" />
  </label>
  <div class="web-form-row">
    <label class="web-field">
      {{ t('notes.whoCanRead') }}
      <select v-model="draft.visibility">
        <option value="private">{{ t('notes.private') }}</option>
        <option value="coach_only">{{ t('notes.coachOnly') }}</option>
        <option value="shared">{{ t('notes.shared') }}</option>
      </select>
    </label>
    <slot />
  </div>
  <div v-if="draft.visibility === 'shared'" class="web-muted small">{{ t('webNotes.sharedHint') }}</div>
</template>

<style scoped>
textarea {
  padding: 8px 10px;
  border: 1px solid var(--ion-color-medium);
  border-radius: 4px;
  background: transparent;
  color: var(--ion-text-color, #000);
  font: inherit;
  font-size: 1rem;
  resize: vertical;
}
</style>
