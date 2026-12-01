<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import type { components } from '@/lib/api-types'
import { canHaveLists } from '@/lib/checklist'
import { average, type Criterion, groupCriteria, latestByArcher, ratingOf } from '@/lib/evaluation'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'
import RatingCell from '../RatingCell.vue'

type Form = components['schemas']['Template']
type Evaluation = components['schemas']['Evaluation']

// One form across the team: a row per archer, a column per criterion of the newest version (grouped), the rating of the
// archer's latest coach evaluation with this form. Self-assessments are left out. Read only; rating stays in the app.
const props = defineProps<{ team: number; template: number }>()
const { t, locale } = useI18n()
const { api } = useWebAuth()

const form = ref<Form | null>(null)
const rows = ref<{ archer: number; name: string; latest?: Evaluation }[] | null>(null)
const error = ref<string | null>(null)
const groups = computed(() => groupCriteria((form.value?.criteria ?? []) as Criterion[]))
const criteria = computed(() => groups.value.flatMap((g) => g.items))

void Promise.all([
  load(() => api.GET('/api/evaluation-templates/{id}/', { params: { path: { id: props.template } } })),
  load(() => api.GET('/api/teams/{team_id}/members/', { params: { path: { team_id: props.team } } })),
  load(() => api.GET('/api/evaluations/', { params: { query: { team: props.team, template: props.template, kind: 'coach' } } })),
]).then(([tpl, members, evaluations]) => {
  for (const r of [tpl, members, evaluations]) if ('error' in r) return void (error.value = r.error)
  if (!('data' in tpl) || !('data' in members) || !('data' in evaluations)) return
  form.value = tpl.data
  // The server filters by form; a server older than that filter answers all of the team's, hence the check here too.
  const latest = latestByArcher(evaluations.data.filter((e) => e.template_id === props.template && e.kind === 'coach'))
  // The team's archers (and coaches who shoot), and whoever else was rated with this form (e.g. a former member).
  const names = new Map(members.data.filter(canHaveLists).map((m) => [m.user_id, m.name]))
  for (const e of latest.values()) if (!names.has(e.archer)) names.set(e.archer, e.archer_name)
  rows.value = [...names].map(([archer, name]) => ({ archer, name, latest: latest.get(archer) })).sort((a, b) => a.name.localeCompare(b.name))
})

const date = (iso?: string) => (iso ? new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: '2-digit' }) : '')
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'evaluations', params: { team } }" class="web-muted small web-back">{{ t('web.backToEvaluations') }}</RouterLink>
    <h1>{{ form?.name ?? t('checklist.grid') }}</h1>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="rows === null || !form" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="rows.length === 0" class="web-muted">{{ t('web.noArchers') }}</p>
  <template v-else>
    <div class="web-grid-box">
      <table class="web-grid">
        <thead>
          <tr>
            <th rowspan="2" class="name">{{ t('web.archerColumn') }}</th>
            <th rowspan="2" class="meta">{{ t('evaluations.date') }}</th>
            <th rowspan="2" class="meta">{{ t('web.averageColumn') }}</th>
            <th v-for="g in groups" :key="g.group" :colspan="g.items.length" class="group-head">{{ g.group }}</th>
          </tr>
          <tr>
            <th v-for="c in criteria" :key="c.key" class="col" :title="c.label"><span>{{ c.label }}</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.archer">
            <th class="name">
              <RouterLink v-if="r.latest" :to="{ name: 'evaluation-archer', params: { team, template, archer: r.archer } }" class="web-row-link">{{ r.name }}</RouterLink>
              <span v-else>{{ r.name }}</span>
            </th>
            <td class="meta">{{ r.latest ? date(r.latest.date) : '' }}</td>
            <td class="meta num">{{ r.latest ? (average(r.latest.scores) ?? '') : '' }}</td>
            <template v-if="r.latest">
              <RatingCell v-for="c in criteria" :key="c.key" :rating="ratingOf(r.latest, c.key)" :scale="r.latest.scale" />
            </template>
            <td v-else :colspan="criteria.length" class="web-muted small">{{ t('web.notRatedYet') }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="web-muted small mt-3">{{ t('web.tableHint') }}</p>
  </template>
</template>
