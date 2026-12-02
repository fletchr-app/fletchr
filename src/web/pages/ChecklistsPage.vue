<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import { type Checklist, type ChecklistTemplate, itemCount, listCounts } from '@/lib/checklist'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

// The checklists of a team: name, items, how many lists were assigned, last change; from here to the editor, assigning and
// the overview (plan 2026-11-30-web-coach-tools.md).
const props = defineProps<{ team: number }>()
const { t, locale } = useI18n()
const { api, coachedTeams } = useWebAuth()

const templates = ref<ChecklistTemplate[] | null>(null)
const lists = ref<Checklist[] | null>(null)
const error = ref<string | null>(null)
const teamName = computed(() => coachedTeams.value?.find((x) => x.id === props.team)?.name ?? '')
const counts = computed(() => listCounts((lists.value ?? []).filter((l) => l.team === props.team)))

watch(
  () => props.team,
  async (team) => {
    templates.value = null
    lists.value = null
    error.value = null
    const [tpl, all] = await Promise.all([
      load(() => api.GET('/api/teams/{team_id}/checklist-templates/', { params: { path: { team_id: team } } })),
      load(() => api.GET('/api/checklists/')),
    ])
    if ('error' in tpl) error.value = tpl.error
    else templates.value = tpl.data
    // Without the lists the table still works, only the count is missing.
    if ('data' in all) lists.value = all.data
  },
  { immediate: true },
)

const date = (iso: string) => new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })
</script>

<template>
  <header class="web-page-head d-flex align-items-start justify-content-between gap-3">
    <div>
      <h1>{{ t('web.checklists') }}</h1>
      <div class="web-muted">{{ teamName }}</div>
    </div>
    <IonButton @click="$router.push({ name: 'checklist-new', params: { team } })">{{ t('checklist.newTemplate') }}</IonButton>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="templates === null" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="templates.length === 0" class="web-muted">{{ t('checklist.noTemplates') }}</p>
  <table v-else class="web-table">
    <thead>
      <tr>
        <th>{{ t('checklist.name') }}</th>
        <th class="num">{{ t('web.itemsColumn') }}</th>
        <th class="num">{{ t('web.listsColumn') }}</th>
        <th>{{ t('web.changedColumn') }}</th>
        <th></th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="template in templates" :key="template.id">
        <td>
          <RouterLink :to="{ name: 'checklist-edit', params: { team, template: template.id } }" class="fw-semibold web-row-link">{{ template.name }}</RouterLink>
          <div v-if="template.description" class="web-muted small">{{ template.description }}</div>
        </td>
        <td class="num">{{ itemCount(template.sections) }}</td>
        <td class="num">{{ lists === null ? '' : (counts.get(template.id) ?? 0) }}</td>
        <td>{{ date(template.updated_at) }}</td>
        <td class="text-end text-nowrap">
          <RouterLink :to="{ name: 'checklist-assign', params: { team, template: template.id } }" class="web-action">{{ t('web.assign') }}</RouterLink>
          <RouterLink :to="{ name: 'checklist-grid', params: { team, template: template.id } }" class="web-action">{{ t('checklist.grid') }}</RouterLink>
        </td>
      </tr>
    </tbody>
  </table>
  <p class="web-muted small mt-3">{{ t('web.copyHint') }}</p>
</template>
