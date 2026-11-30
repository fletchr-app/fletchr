<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import ChecklistGrid from '@/components/ChecklistGrid.vue'
import { type Checklist, type ChecklistTemplate, gridOf } from '@/lib/checklist'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

// The overview of a template: every archer with a list of it, every item, grouped by section. Read only; ticking stays in the app.
const props = defineProps<{ team: number; template: number }>()
const { t } = useI18n()
const { api } = useWebAuth()

const template = ref<ChecklistTemplate | null>(null)
const lists = ref<Checklist[] | null>(null)
const error = ref<string | null>(null)
const rows = computed(() => gridOf(lists.value ?? []))

void Promise.all([
  load(() => api.GET('/api/checklist-templates/{id}/', { params: { path: { id: props.template } } })),
  load(() => api.GET('/api/checklists/', { params: { query: { template: props.template } } })),
]).then(([tpl, all]) => {
  if ('error' in tpl) return void (error.value = tpl.error)
  if ('error' in all) return void (error.value = all.error)
  template.value = tpl.data
  lists.value = all.data
})
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'checklists', params: { team } }" class="web-muted small web-back">{{ t('web.backToChecklists') }}</RouterLink>
    <h1>{{ template?.name ?? t('checklist.grid') }}</h1>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="lists === null || !template" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="rows.length === 0" class="web-muted">{{ t('checklist.noneAssigned') }}</p>
  <ChecklistGrid v-else :sections="template.sections" :rows="rows" detailed />
</template>
