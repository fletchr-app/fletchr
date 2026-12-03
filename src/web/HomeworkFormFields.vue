<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { HomeworkDraft } from '@/lib/homework-form'

// What can also be changed after homework was given. The slot is for how often, next to the last day.
defineProps<{ repeating: boolean }>()
const draft = defineModel<HomeworkDraft>({ required: true })
const { t } = useI18n()
</script>

<template>
  <label class="web-field">{{ t('homework.fieldTitle') }}<input v-model="draft.title" type="text" maxlength="150" /></label>
  <label class="web-field">{{ t('homework.description') }}<textarea v-model="draft.description" rows="4" maxlength="4000" /></label>
  <label class="web-field">{{ t('homework.linkField') }}<input v-model="draft.link" type="text" inputmode="url" /></label>
  <div class="web-form-row">
    <slot />
    <label class="web-field">{{ t(repeating ? 'homework.lastDay' : 'homework.due') }}<input v-model="draft.due_on" type="date" /></label>
  </div>
</template>
