<script setup lang="ts">
import { IonSelect, IonSelectOption } from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import ChipGroup from '@/components/ChipGroup.vue'
import type { components } from '@/lib/api-types'
import { timeZone } from '@/lib/profile'
import { busiestWeek, share, trendDomain } from '@/lib/team-stats'
import { formatDistance } from '@/lib/units'

import { unitsOf } from '../units'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'
import TeamTrendChart from '../TeamTrendChart.vue'

type Stats = components['schemas']['TeamStats']
type Period = '4' | '12' | '26' | '52'

// A team's training week by week (#206): arrows per archer and week, the latest session; with the team's ranking switch
// also the averages on one face and distance side by side. Read only.
const props = defineProps<{ team: number }>()
const { t, locale } = useI18n()
const { api, coachedTeams, me } = useWebAuth()

const period = ref<Period>('12')
const choice = ref<string | null>(null) // "face|distance", null = the server's default
const stats = ref<Stats | null>(null)
const error = ref<string | null>(null)
const chosen = ref<number | null>(null)
const teamName = computed(() => coachedTeams.value?.find((x) => x.id === props.team)?.name ?? '')

let asked = 0
async function reload() {
  const ask = ++asked
  error.value = null
  const [face, distance] = choice.value?.split('|') ?? []
  const query = { weeks: Number(period.value), tz: timeZone(), ...(face && distance ? { face, distance_m: Number(distance) } : {}) }
  const r = await load(() => api.GET('/api/teams/{team_id}/stats/', { params: { path: { team_id: props.team }, query } }))
  if (ask !== asked) return // a newer request is on its way
  if ('error' in r) error.value = r.error
  else stats.value = r.data
}
watch(
  () => props.team,
  () => {
    stats.value = null
    choice.value = null
    chosen.value = null
    void reload()
  },
  { immediate: true },
)
watch([period, choice], () => void reload())

const periods = computed(() => (['4', '12', '26', '52'] as const).map((value) => ({ value, label: t('webStats.weeks', { n: Number(value) }) })))
const busiest = computed(() => busiestWeek(stats.value?.rows ?? []))
const domain = computed(() => (stats.value?.max_value ? trendDomain(stats.value.rows, stats.value.max_value) : null))
const current = computed(() => (stats.value?.face ? `${stats.value.face}|${stats.value.distance_m}` : null))
const scored = computed(() => stats.value?.rows.filter((r) => r.scored_arrows) ?? [])

const tint = (part: number) => (part > 0 ? { background: `color-mix(in srgb, var(--ion-color-primary) ${Math.round(part * 45)}%, transparent)` } : undefined)
const averageTint = (v: number | null | undefined) => (v == null || !domain.value ? undefined : tint(share(v - domain.value.lo, domain.value.hi - domain.value.lo)))
const week = (iso: string) => {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y!, m! - 1, d).toLocaleDateString(locale.value, { day: 'numeric', month: 'numeric' })
}
const day = (iso: string) => new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: '2-digit' })
const distance = (m: string) => formatDistance(m, unitsOf(me.value))
const archerLink = (userId: number, name: string) => ({ name: 'team-stats-archer', params: { team: props.team, archer: userId }, query: { name, weeks: period.value } })
</script>

<template>
  <header class="web-page-head">
    <h1>{{ t('webStats.title') }}</h1>
    <div class="web-muted">{{ teamName }}</div>
  </header>
  <ChipGroup v-model="period" :options="periods" class="mb-3" />
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="stats === null" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="stats.rows.length === 0" class="web-muted">{{ t('web.noArchers') }}</p>
  <template v-else>
    <h2 class="h5">{{ t('webStats.arrowsTitle') }}</h2>
    <div class="web-grid-box">
      <table class="web-grid">
        <thead>
          <tr>
            <th class="name">{{ t('web.archerColumn') }}</th>
            <th class="meta">{{ t('webStats.lastSession') }}</th>
            <th class="meta num">{{ t('webStats.arrowsColumn') }}</th>
            <th v-for="w in stats.weeks" :key="w" class="meta num" :title="t('stats.weekOf', { date: day(w) })">{{ week(w) }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in stats.rows" :key="r.user_id">
            <th class="name"><RouterLink :to="archerLink(r.user_id, r.name)" class="web-row-link">{{ r.name }}</RouterLink></th>
            <td class="meta">
              <template v-if="r.last_session">{{ day(r.last_session.started_at) }} · {{ t(`sessionType.${r.last_session.type || 'unset'}`) }}</template>
              <span v-else class="web-muted">{{ t('webStats.never') }}</span>
            </td>
            <td class="meta num fw-semibold">{{ r.arrows }}</td>
            <td v-for="(n, i) in r.weeks" :key="i" class="meta num week" :class="{ 'web-muted': n === 0 }" :style="tint(share(n, busiest))">{{ n || '·' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="web-muted small mt-2">{{ t('webStats.arrowsHint') }}</p>

    <h2 class="h5 mt-4">{{ t('webStats.averagesTitle') }}</h2>
    <p v-if="!stats.ranking" class="web-muted">{{ t('webStats.rankingOff') }}</p>
    <p v-else-if="stats.choices.length === 0" class="web-muted">{{ t('webStats.noAverages') }}</p>
    <template v-else>
      <IonSelect
        :value="current"
        :label="t('webStats.faceAndDistance')"
        interface="popover"
        class="web-face-select mb-2"
        @ion-change="choice = $event.detail.value"
      >
        <IonSelectOption v-for="c in stats.choices" :key="`${c.face}|${c.distance_m}`" :value="`${c.face}|${c.distance_m}`">
          {{ t('webStats.choice', { face: c.face_name, distance: distance(c.distance_m), n: c.arrows }) }}
        </IonSelectOption>
      </IonSelect>
      <TeamTrendChart :weeks="stats.weeks" :rows="stats.rows" :max-value="stats.max_value!" :chosen="chosen" @choose="chosen = $event" />
      <div v-if="scored.length" class="web-grid-box mt-3">
        <table class="web-grid">
          <thead>
            <tr>
              <th class="name">{{ t('web.archerColumn') }}</th>
              <th class="meta num">{{ t('web.averageColumn') }}</th>
              <th class="meta num">{{ t('webStats.scoredColumn') }}</th>
              <th v-for="w in stats.weeks" :key="w" class="meta num">{{ week(w) }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in scored" :key="r.user_id" :class="{ 'web-chosen': chosen === r.user_id }">
              <th class="name">
                <button type="button" class="web-link-button web-row-link" :aria-pressed="chosen === r.user_id" @click="chosen = chosen === r.user_id ? null : r.user_id">{{ r.name }}</button>
              </th>
              <td class="meta num fw-semibold">{{ r.average?.toFixed(2) }}</td>
              <td class="meta num">{{ r.scored_arrows }}</td>
              <td v-for="(v, i) in r.averages ?? []" :key="i" class="meta num week" :class="{ 'web-muted': v == null }" :style="averageTint(v)">{{ v == null ? '·' : v.toFixed(1) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="web-muted small mt-2">{{ t('webStats.averagesHint') }}</p>
    </template>
  </template>
</template>
