<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import type { components } from '@/lib/api-types'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

type Form = components['schemas']['Template']

// The evaluation forms of a team: name, criteria, version, last change; from here to the editor and the team table
// (plan 2026-12-01-web-evaluations.md). Rating an archer stays in the app.
const props = defineProps<{ team: number }>()
const { t, locale } = useI18n()
const { api, coachedTeams } = useWebAuth()

const forms = ref<Form[] | null>(null)
const error = ref<string | null>(null)
const teamName = computed(() => coachedTeams.value?.find((x) => x.id === props.team)?.name ?? '')

watch(
  () => props.team,
  async (team) => {
    forms.value = null
    error.value = null
    const r = await load(() => api.GET('/api/teams/{team_id}/evaluation-templates/', { params: { path: { team_id: team } } }))
    if ('error' in r) error.value = r.error
    else forms.value = r.data
  },
  { immediate: true },
)

const date = (iso: string) => new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })
</script>

<template>
  <header class="web-page-head d-flex align-items-start justify-content-between gap-3">
    <div>
      <h1>{{ t('web.evaluations') }}</h1>
      <div class="web-muted">{{ teamName }}</div>
    </div>
    <IonButton @click="$router.push({ name: 'evaluation-form-new', params: { team } })">{{ t('evaluations.newForm') }}</IonButton>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="forms === null" class="web-muted">{{ t('common.loading') }}</p>
  <table v-else class="web-table">
    <thead>
      <tr>
        <th>{{ t('evaluations.formName') }}</th>
        <th class="num">{{ t('web.criteriaColumn') }}</th>
        <th class="num">{{ t('web.versionColumn') }}</th>
        <th>{{ t('web.changedColumn') }}</th>
        <th></th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="form in forms" :key="form.id">
        <td>
          <RouterLink :to="{ name: 'evaluation-form-edit', params: { team, template: form.id } }" class="fw-semibold web-row-link">{{ form.name }}</RouterLink>
        </td>
        <td class="num">{{ form.criteria.length }}</td>
        <td class="num">{{ form.version }}</td>
        <td>{{ date(form.updated_at) }}</td>
        <td class="text-end text-nowrap">
          <RouterLink :to="{ name: 'evaluation-table', params: { team, template: form.id } }" class="web-action">{{ t('checklist.grid') }}</RouterLink>
        </td>
      </tr>
    </tbody>
  </table>
  <p class="web-muted small mt-3">{{ t('evaluations.versionHint') }} {{ t('web.rateInApp') }}</p>
</template>
