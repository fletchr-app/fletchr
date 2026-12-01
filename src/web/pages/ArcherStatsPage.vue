<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRoute } from 'vue-router'

import GroupTrend from '@/components/GroupTrend.vue'
import ScoreChart from '@/components/ScoreChart.vue'
import VolumeChart from '@/components/VolumeChart.vue'
import type { components } from '@/lib/api-types'
import { timeZone } from '@/lib/profile'

import { load } from '../load'
import { unitsOf } from '../units'
import { useWebAuth } from '../useWebAuth'

type Stats = components['schemas']['Stats']

// One archer's statistics (#206), as the app shows them to their coach: volume per week, and per face and distance the
// score trend, the rings and the group. The name and the period come from the team page.
const props = defineProps<{ team: number; archer: number }>()
const { t } = useI18n()
const route = useRoute()
const { api, me } = useWebAuth()
const name = typeof route.query.name === 'string' ? route.query.name : ''
const weeks = Math.min(52, Math.max(1, Number(route.query.weeks) || 12))

const stats = ref<Stats | null>(null)
const error = ref<string | null>(null)
const units = computed(() => unitsOf(me.value))

watch(
  () => [props.team, props.archer],
  async () => {
    stats.value = null
    error.value = null
    const r = await load(() => api.GET('/api/stats/', { params: { query: { owner: props.archer, tz: timeZone(), weeks } } }))
    if ('error' in r) error.value = r.error
    else stats.value = r.data
  },
  { immediate: true },
)
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'team-stats', params: { team } }" class="web-muted small web-back">{{ t('webStats.back') }}</RouterLink>
    <h1>{{ name ? t('stats.titleFor', { name }) : t('webStats.title') }}</h1>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="stats === null" class="web-muted">{{ t('common.loading') }}</p>
  <div v-else class="web-archer-stats">
    <div class="d-flex gap-5 mb-2">
      <div v-for="tile in [[t('stats.thisWeek'), stats.volume.this_week], [t('stats.thisMonth'), stats.volume.this_month], [t('stats.allTime'), stats.volume.total]]" :key="tile[0]">
        <div class="web-muted">{{ tile[0] }}</div>
        <div class="fs-2 fw-semibold">{{ tile[1] }}</div>
      </div>
    </div>
    <div class="web-muted">{{ t('stats.arrowsShot') }}</div>
    <VolumeChart :weeks="stats.volume.weeks" />
    <h2 class="h5 mt-4">{{ t('stats.averageScore') }}</h2>
    <p v-if="stats.scores.length === 0" class="web-muted">{{ t('stats.noScored') }}</p>
    <div v-for="group in stats.scores" :key="`${group.face}-${group.distance_m}`" class="web-stats-pair">
      <ScoreChart :group="group" :units="units" />
      <GroupTrend :group="group" :units="units" />
    </div>
  </div>
</template>
