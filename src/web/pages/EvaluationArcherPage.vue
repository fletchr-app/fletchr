<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import type { components } from '@/lib/api-types'
import { average, byDate, type Criterion, groupCriteria, historyCriteria, ratingOf } from '@/lib/evaluation'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'
import RatingCell from '../RatingCell.vue'

type Form = components['schemas']['Template']
type Evaluation = components['schemas']['Evaluation']

// One archer and one form over time: a row per criterion, a column per coach evaluation, oldest on the left. Criteria that
// only older versions of the form had stay as rows, so what was rated then is still there. Read only.
const props = defineProps<{ team: number; template: number; archer: number }>()
const { t, locale } = useI18n()
const { api } = useWebAuth()

const form = ref<Form | null>(null)
const evaluations = ref<Evaluation[] | null>(null)
const error = ref<string | null>(null)
const groups = computed(() =>
  groupCriteria(historyCriteria((form.value?.criteria ?? []) as Criterion[], (evaluations.value ?? []).map((e) => ({ criteria: e.criteria as Criterion[] })))),
)

void Promise.all([
  load(() => api.GET('/api/evaluation-templates/{id}/', { params: { path: { id: props.template } } })),
  load(() => api.GET('/api/evaluations/', { params: { query: { team: props.team, template: props.template, kind: 'coach', archer: props.archer } } })),
]).then(([tpl, list]) => {
  if ('error' in tpl) return void (error.value = tpl.error)
  if ('error' in list) return void (error.value = list.error)
  form.value = tpl.data
  evaluations.value = byDate(list.data.filter((e) => e.template_id === props.template)) // as in the table: an older server ignores `template`
})

const date = (iso?: string) => (iso ? new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' }) : '')
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'evaluation-table', params: { team, template } }" class="web-muted small web-back">‹ {{ form?.name ?? t('checklist.grid') }}</RouterLink>
    <h1>{{ evaluations?.[0]?.archer_name ?? t('evaluations.title') }}</h1>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="evaluations === null || !form" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="evaluations.length === 0" class="web-muted">{{ t('evaluations.empty') }}</p>
  <div v-else class="web-grid-box">
    <table class="web-grid">
      <thead>
        <tr>
          <th class="name">{{ t('evaluations.criterion') }}</th>
          <th v-for="e in evaluations" :key="e.id" class="when">
            <div>{{ date(e.date) }}</div>
            <div class="web-muted small fw-normal">{{ e.author_name }}</div>
            <div class="web-muted small fw-normal">{{ e.visibility === 'shared' ? t('evaluations.shared') : t('evaluations.coachOnly') }}</div>
          </th>
        </tr>
      </thead>
      <tbody>
        <template v-for="g in groups" :key="g.group">
          <tr>
            <th :colspan="evaluations.length + 1" class="group-row">{{ g.group }}</th>
          </tr>
          <tr v-for="c in g.items" :key="c.key">
            <th class="name fw-normal">{{ c.label }}</th>
            <RatingCell v-for="e in evaluations" :key="e.id" :rating="ratingOf(e, c.key)" :scale="e.scale" />
          </tr>
        </template>
        <tr>
          <th class="name">{{ t('web.averageColumn') }}</th>
          <td v-for="e in evaluations" :key="e.id" class="rating fw-semibold">{{ average(e.scores) ?? '' }}</td>
        </tr>
        <tr>
          <th class="name">{{ t('evaluations.overallComment') }}</th>
          <td v-for="e in evaluations" :key="e.id" class="text small">{{ e.comment }}</td>
        </tr>
        <tr>
          <th class="name">{{ t('evaluations.goals') }}</th>
          <td v-for="e in evaluations" :key="e.id" class="text small">{{ e.goals }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
