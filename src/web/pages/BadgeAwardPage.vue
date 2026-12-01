<script setup lang="ts">
import { IonButton, IonCheckbox } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import BadgeIcon from '@/components/BadgeIcon.vue'
import type { components } from '@/lib/api-types'
import type { Badge } from '@/lib/badges'
import { canHaveLists, eachInTurn } from '@/lib/checklist'

import { confirm } from '../confirm'
import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

type Member = components['schemas']['Member']

// Award one badge to several archers at once: one PUT each (safe to repeat; each archer gets a push), one after the other with
// progress, as assigning a checklist. Who has it already is shown with the date and can have it taken back, after a question.
const props = defineProps<{ team: number; badge: number }>()
const { t, locale } = useI18n()
const { api } = useWebAuth()

const badge = ref<Badge | null>(null)
const archers = ref<Member[] | null>(null)
const chosen = ref(new Set<number>())
const error = ref<string | null>(null)
const running = ref(false)
const done = ref(0)
const total = ref(0)
const failed = ref<Member[]>([])
const awarded = ref<number | null>(null)

async function loadAll() {
  const [badges, members] = await Promise.all([
    load(() => api.GET('/api/teams/{team_id}/badges/', { params: { path: { team_id: props.team } } })),
    load(() => api.GET('/api/teams/{team_id}/members/', { params: { path: { team_id: props.team } } })),
  ])
  if ('error' in badges) return void (error.value = badges.error)
  if ('error' in members) return void (error.value = members.error)
  badge.value = badges.data.find((b) => b.id === props.badge) ?? null
  if (!badge.value) return void (error.value = t('web.badgeNotFound'))
  archers.value = members.data.filter(canHaveLists).sort((a, b) => a.name.localeCompare(b.name))
}
void loadAll()

const held = (m: Member) => m.badges?.find((b) => b.id === props.badge)
const open = computed(() => archers.value?.filter((a) => !held(a)) ?? [])
const allChosen = computed(() => open.value.length > 0 && open.value.every((a) => chosen.value.has(a.user_id)))
function toggle(id: number, on: boolean) {
  const next = new Set(chosen.value)
  if (on) next.add(id)
  else next.delete(id)
  chosen.value = next
}
const toggleAll = (on: boolean) => (chosen.value = new Set(on ? open.value.map((a) => a.user_id) : []))

async function award(targets: Member[]) {
  running.value = true
  failed.value = []
  awarded.value = null
  done.value = 0
  total.value = targets.length
  const one = async (m: Member) => {
    const { response } = await api.PUT('/api/badges/{id}/awards/{user_id}/', { params: { path: { id: props.badge, user_id: m.user_id } } })
    return response.ok
  }
  failed.value = await eachInTurn(targets, one, (n) => (done.value = n))
  awarded.value = targets.length - failed.value.length
  running.value = false
  chosen.value = new Set(failed.value.map((m) => m.user_id))
  await loadAll()
}
const awardChosen = () => award(open.value.filter((a) => chosen.value.has(a.user_id)))

async function takeBack(m: Member) {
  if (!(await confirm(t('web.takeBackHeader'), t('web.takeBackMessage', { badge: badge.value!.name, name: m.name }), t('badges.takeBack'), 'destructive'))) return
  error.value = null
  const { response } = await api.DELETE('/api/badges/{id}/awards/{user_id}/', { params: { path: { id: props.badge, user_id: m.user_id } } }).catch(() => ({ response: null }))
  if (!response?.ok) return void (error.value = response ? t('web.notTakenBack') : t('common.serverNotReachable'))
  await loadAll()
}

const date = (iso: string) => new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'badges', params: { team } }" class="web-muted small web-back">{{ t('web.backToBadges') }}</RouterLink>
    <div class="d-flex align-items-center gap-3">
      <BadgeIcon v-if="badge" :icon="badge.icon" :color="badge.color" :name="badge.name" :size="40" />
      <div>
        <h1>{{ t('badges.award') }}</h1>
        <div v-if="badge" class="web-muted">{{ badge.name }}</div>
      </div>
    </div>
  </header>
  <div v-if="error" class="text-danger mb-2" role="alert">{{ error }}</div>
  <p v-if="!error && archers === null" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="archers?.length === 0" class="web-muted">{{ t('web.noArchers') }}</p>
  <template v-else-if="archers">
    <table class="web-table web-assign">
      <thead>
        <tr>
          <th class="pick">
            <IonCheckbox :checked="allChosen" :disabled="running || open.length === 0" :aria-label="t('web.chooseAll')" @ion-change="toggleAll($event.detail.checked)" />
          </th>
          <th>{{ t('web.archerColumn') }}</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="a in archers" :key="a.user_id">
          <td class="pick">
            <IonCheckbox v-if="!held(a)" :checked="chosen.has(a.user_id)" :disabled="running" :aria-label="a.name" @ion-change="toggle(a.user_id, $event.detail.checked)" />
          </td>
          <td>{{ a.name }}</td>
          <td class="text-end text-nowrap">
            <template v-if="held(a)">
              <span class="web-muted small">{{ t('web.hasBadgeSince', { date: date(held(a)!.awarded_at) }) }}</span>
              <button type="button" class="web-action web-link-button" :disabled="running" @click="takeBack(a)">{{ t('badges.takeBack') }}</button>
            </template>
          </td>
        </tr>
      </tbody>
    </table>
    <div class="d-flex align-items-center gap-3 mt-3 web-button-row">
      <IonButton :disabled="running || chosen.size === 0" @click="awardChosen">{{ t('web.awardTo', { n: chosen.size }, chosen.size) }}</IonButton>
      <span v-if="running" class="web-muted" role="status">{{ t('web.awarding', { done, total }) }}</span>
      <span v-else-if="awarded !== null" role="status">{{ t('web.awarded', { n: awarded }, awarded) }}</span>
    </div>
    <div v-if="failed.length && !running" class="text-danger mt-2" role="alert">
      {{ t('web.awardFailed', { names: failed.map((m) => m.name).join(', ') }) }}
      <IonButton size="small" fill="outline" class="ms-2" @click="award(failed)">{{ t('web.tryAgain') }}</IonButton>
    </div>
    <p class="web-muted small mt-3">{{ t('web.awardHint') }}</p>
  </template>
</template>

<style scoped>
.web-assign {
  max-width: 720px;
}
.web-assign .pick {
  width: 48px;
}
</style>
