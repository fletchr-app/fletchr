<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import { useHomeworkText } from '@/composables/useHomeworkText'
import { byGroup, type Homework, isUpToDate } from '@/lib/homework'
import { dayKey } from '@/lib/schedule'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

// The homework given in a team (#177), newest first, with how many archers are up to date.
const props = defineProps<{ team: number }>()
const { t } = useI18n()
const { api, coachedTeams } = useWebAuth()
const { day } = useHomeworkText()

const rows = ref<Homework[] | null>(null)
const error = ref<string | null>(null)
const today = ref('')
const teamName = computed(() => coachedTeams.value?.find((x) => x.id === props.team)?.name ?? '')
const groups = computed(() => byGroup(rows.value ?? []).map((g) => ({ ...g[0]!, count: g.length, done: g.filter((h) => isUpToDate(h, today.value)).length })))

watch(
  () => props.team,
  async (team) => {
    rows.value = error.value = null
    const r = await load(() => api.GET('/api/homework/'))
    if (team !== props.team) return
    today.value = dayKey(new Date().toISOString())
    if ('error' in r) error.value = r.error
    else rows.value = r.data.filter((h) => h.team === team)
  },
  { immediate: true },
)
</script>

<template>
  <header class="web-page-head d-flex align-items-start justify-content-between gap-3">
    <div>
      <h1>{{ t('homework.title') }}</h1>
      <div class="web-muted">{{ teamName }}</div>
    </div>
    <IonButton @click="$router.push({ name: 'homework-new', params: { team } })">{{ t('homework.new') }}</IonButton>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="rows === null" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="groups.length === 0" class="web-muted">{{ t('homework.none') }}</p>
  <table v-else class="web-table">
    <thead>
      <tr>
        <th>{{ t('homework.fieldTitle') }}</th>
        <th>{{ t('homework.for') }}</th>
        <th>{{ t('webHomework.given') }}</th>
        <th>{{ t('homework.lastDay') }}</th>
        <th class="num">{{ t('homework.markDone') }}</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="g in groups" :key="g.group">
        <td>
          <RouterLink :to="{ name: 'homework-group', params: { team, group: g.group } }" class="fw-semibold web-row-link">{{ g.title }}</RouterLink>
          <div v-if="g.per_week" class="web-muted small">{{ t('homework.perWeek', g.per_week) }}</div>
        </td>
        <td>{{ g.count === 1 ? g.archer_name : t('webHomework.archers', { n: g.count }) }}</td>
        <td class="text-nowrap">{{ day(g.starts_on) }}</td>
        <td class="text-nowrap">{{ g.due_on ? day(g.due_on) : t('homework.noDate') }}</td>
        <td class="num">{{ g.done }}/{{ g.count }}</td>
      </tr>
    </tbody>
  </table>
  <p class="web-muted small mt-3">{{ t('webHomework.listHint') }}</p>
</template>
