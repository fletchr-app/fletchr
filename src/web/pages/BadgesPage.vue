<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import BadgeIcon from '@/components/BadgeIcon.vue'
import type { Badge } from '@/lib/badges'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

// The badges of a team (#194): mark, name, how many have it; from here to the editor, awarding to several archers and the
// table of who has what.
const props = defineProps<{ team: number }>()
const { t } = useI18n()
const { api, coachedTeams } = useWebAuth()

const badges = ref<Badge[] | null>(null)
const error = ref<string | null>(null)
const teamName = computed(() => coachedTeams.value?.find((x) => x.id === props.team)?.name ?? '')

watch(
  () => props.team,
  async (team) => {
    badges.value = null
    error.value = null
    const r = await load(() => api.GET('/api/teams/{team_id}/badges/', { params: { path: { team_id: team } } }))
    if ('error' in r) error.value = r.error
    else badges.value = r.data
  },
  { immediate: true },
)
</script>

<template>
  <header class="web-page-head d-flex align-items-start justify-content-between gap-3">
    <div>
      <h1>{{ t('web.badges') }}</h1>
      <div class="web-muted">{{ teamName }}</div>
    </div>
    <IonButton @click="$router.push({ name: 'badge-new', params: { team } })">{{ t('badges.newBadge') }}</IonButton>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="badges === null" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="badges.length === 0" class="web-muted">{{ t('badges.none') }}</p>
  <template v-else>
    <table class="web-table">
      <thead>
        <tr>
          <th class="mark"></th>
          <th>{{ t('badges.name') }}</th>
          <th class="num">{{ t('web.holdersColumn') }}</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="b in badges" :key="b.id">
          <td class="mark"><BadgeIcon :icon="b.icon" :color="b.color" :name="b.name" /></td>
          <td>
            <RouterLink :to="{ name: 'badge-edit', params: { team, badge: b.id } }" class="fw-semibold web-row-link">{{ b.name }}</RouterLink>
            <div v-if="b.description" class="web-muted small">{{ b.description }}</div>
          </td>
          <td class="num">{{ b.holders.length }}</td>
          <td class="text-end text-nowrap">
            <RouterLink :to="{ name: 'badge-award', params: { team, badge: b.id } }" class="web-action">{{ t('badges.awardShort') }}</RouterLink>
          </td>
        </tr>
      </tbody>
    </table>
    <p class="mt-3">
      <RouterLink :to="{ name: 'badge-holders', params: { team } }" class="web-action ms-0">{{ t('web.whoHasWhat') }}</RouterLink>
    </p>
  </template>
  <p class="web-muted small mt-3">{{ t('web.badgesHint') }}</p>
</template>

<style scoped>
.web-table .mark {
  width: 56px;
  vertical-align: middle;
}
</style>
