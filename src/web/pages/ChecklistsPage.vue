<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { type ChecklistTemplate, itemCount } from '@/lib/checklist'
import { errorMessage } from '@/lib/errors'

import { useWebAuth } from '../useWebAuth'

// The checklists of a team. Stage 1 lists them; the editor, assigning and the grid follow (plan 2026-11-30-web-coach-tools.md).
const props = defineProps<{ team: number }>()
const { t, locale } = useI18n()
const { api, coachedTeams } = useWebAuth()

const templates = ref<ChecklistTemplate[] | null>(null)
const error = ref<string | null>(null)
const teamName = computed(() => coachedTeams.value?.find((x) => x.id === props.team)?.name ?? '')

watch(
  () => props.team,
  async (team) => {
    templates.value = null
    error.value = null
    try {
      const { data, error: refused } = await api.GET('/api/teams/{team_id}/checklist-templates/', { params: { path: { team_id: team } } })
      if (data) templates.value = data
      else error.value = errorMessage(refused)
    } catch {
      error.value = t('common.serverNotReachable')
    }
  },
  { immediate: true },
)

const date = (iso: string) => new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })
</script>

<template>
  <header class="web-page-head">
    <h1>{{ t('web.checklists') }}</h1>
    <div class="web-muted">{{ teamName }}</div>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="templates === null" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="templates.length === 0" class="web-muted">{{ t('checklist.noTemplates') }}</p>
  <table v-else class="web-table">
    <thead>
      <tr>
        <th>{{ t('checklist.name') }}</th>
        <th class="num">{{ t('web.itemsColumn') }}</th>
        <th>{{ t('web.changedColumn') }}</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="template in templates" :key="template.id">
        <td>
          <div class="fw-semibold">{{ template.name }}</div>
          <div v-if="template.description" class="web-muted small">{{ template.description }}</div>
        </td>
        <td class="num">{{ itemCount(template.sections) }}</td>
        <td>{{ date(template.updated_at) }}</td>
      </tr>
    </tbody>
  </table>
  <p class="web-muted small mt-3">{{ t('web.editorNext') }}</p>
</template>
