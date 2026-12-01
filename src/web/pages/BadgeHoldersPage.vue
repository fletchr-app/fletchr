<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'

import BadgeIcon from '@/components/BadgeIcon.vue'
import type { components } from '@/lib/api-types'
import type { Badge } from '@/lib/badges'
import { canHaveLists } from '@/lib/checklist'

import { confirm } from '../confirm'
import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

type Member = components['schemas']['Member']

// Who in the team has which badge: a row per archer, a column per badge. A held badge can be taken back from here, after a
// question; awarding is on the badge's own page (several archers at once). Former members are not rows: the server answers
// only the team's members by name.
const props = defineProps<{ team: number }>()
const { t, locale } = useI18n()
const { api } = useWebAuth()

const badges = ref<Badge[] | null>(null)
const archers = ref<Member[] | null>(null)
const error = ref<string | null>(null)

async function loadAll() {
  const [b, members] = await Promise.all([
    load(() => api.GET('/api/teams/{team_id}/badges/', { params: { path: { team_id: props.team } } })),
    load(() => api.GET('/api/teams/{team_id}/members/', { params: { path: { team_id: props.team } } })),
  ])
  if ('error' in b) return void (error.value = b.error)
  if ('error' in members) return void (error.value = members.error)
  badges.value = b.data
  archers.value = members.data.filter(canHaveLists).sort((x, y) => x.name.localeCompare(y.name))
}
void loadAll()

const held = (m: Member, badge: number) => m.badges?.find((b) => b.id === badge)
const date = (iso: string) => new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })

async function takeBack(m: Member, b: Badge) {
  if (!(await confirm(t('web.takeBackHeader'), t('web.takeBackMessage', { badge: b.name, name: m.name }), t('badges.takeBack'), 'destructive'))) return
  error.value = null
  const { response } = await api.DELETE('/api/badges/{id}/awards/{user_id}/', { params: { path: { id: b.id, user_id: m.user_id } } }).catch(() => ({ response: null }))
  if (!response?.ok) return void (error.value = response ? t('web.notTakenBack') : t('common.serverNotReachable'))
  await loadAll()
}
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'badges', params: { team } }" class="web-muted small web-back">{{ t('web.backToBadges') }}</RouterLink>
    <h1>{{ t('web.whoHasWhat') }}</h1>
  </header>
  <div v-if="error" class="text-danger mb-2" role="alert">{{ error }}</div>
  <p v-if="!error && (badges === null || archers === null)" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="badges?.length === 0" class="web-muted">{{ t('badges.none') }}</p>
  <p v-else-if="archers?.length === 0" class="web-muted">{{ t('web.noArchers') }}</p>
  <template v-else-if="badges && archers">
    <div class="web-grid-box">
      <table class="web-grid">
        <thead>
          <tr>
            <th class="name">{{ t('web.archerColumn') }}</th>
            <th v-for="b in badges" :key="b.id" class="badge-col" :title="b.name">
              <RouterLink :to="{ name: 'badge-award', params: { team, badge: b.id } }" class="web-row-link d-inline-flex flex-column align-items-center gap-1">
                <span class="badge-name">{{ b.name }}</span>
                <BadgeIcon :icon="b.icon" :color="b.color" :name="b.name" :size="24" />
              </RouterLink>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="a in archers" :key="a.user_id">
            <th class="name">{{ a.name }}</th>
            <td v-for="b in badges" :key="b.id" class="held">
              <button
                v-if="held(a, b.id)"
                type="button"
                class="held-button"
                :title="t('web.heldTitle', { date: date(held(a, b.id)!.awarded_at), name: held(a, b.id)!.awarded_by_name || t('badges.formerCoach') })"
                :aria-label="t('web.takeBackFrom', { badge: b.name, name: a.name })"
                @click="takeBack(a, b)"
              >
                <BadgeIcon :icon="b.icon" :color="b.color" :name="b.name" :size="24" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="web-muted small mt-3">{{ t('web.holdersHint') }}</p>
  </template>
</template>

<style scoped>
.web-grid .held {
  text-align: center;
  min-width: 44px;
}
.held-button {
  padding: 2px;
  border: none;
  background: none;
  border-radius: 50%;
  cursor: pointer;
}
.held-button:hover {
  outline: 2px solid var(--ion-color-danger);
}
/* The badge name runs upwards like the column titles of the other tables, with the mark below it. */
.web-grid .badge-name {
  max-height: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  writing-mode: vertical-rl;
  transform: rotate(180deg);
  font-weight: 400;
  font-size: 0.8rem;
}
.web-grid .badge-col {
  text-align: center;
}
.web-grid tbody .name {
  font-weight: 400;
}
</style>
