<script setup lang="ts">
import { IonButton, IonCheckbox } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { components } from '@/lib/api-types'
import { canHaveLists, type ChecklistTemplate, eachInTurn, openListArchers } from '@/lib/checklist'
import { newId } from '@/lib/uuid'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

type Member = components['schemas']['Member']

// Assign a template to several archers at once: one new list each, the same write the app makes (PUT with a new uid, safe
// to repeat), one after the other with progress. Archers with an open list of this template are marked, not left out:
// a second list may be meant (a new course).
const props = defineProps<{ team: number; template: number }>()
const { t } = useI18n()
const { api } = useWebAuth()

const template = ref<ChecklistTemplate | null>(null)
const archers = ref<Member[] | null>(null)
const open = ref(new Set<number>())
const chosen = ref(new Set<number>())
const error = ref<string | null>(null)
const running = ref(false)
const done = ref(0)
const total = ref(0)
const failed = ref<Member[]>([])
const assigned = ref<number | null>(null)

async function loadAll() {
  const [tpl, members, lists] = await Promise.all([
    load(() => api.GET('/api/checklist-templates/{id}/', { params: { path: { id: props.template } } })),
    load(() => api.GET('/api/teams/{team_id}/members/', { params: { path: { team_id: props.team } } })),
    load(() => api.GET('/api/checklists/', { params: { query: { template: props.template } } })),
  ])
  if ('error' in tpl) return void (error.value = tpl.error)
  if ('error' in members) return void (error.value = members.error)
  template.value = tpl.data
  archers.value = members.data.filter(canHaveLists).sort((a, b) => a.name.localeCompare(b.name))
  if ('data' in lists) open.value = openListArchers(lists.data, props.template)
}
void loadAll()

const allChosen = computed(() => !!archers.value?.length && archers.value.every((a) => chosen.value.has(a.user_id)))
function toggle(id: number, on: boolean) {
  const next = new Set(chosen.value)
  if (on) next.add(id)
  else next.delete(id)
  chosen.value = next
}
function toggleAll(on: boolean) {
  chosen.value = new Set(on ? archers.value!.map((a) => a.user_id) : [])
}

async function assign(targets: Member[]) {
  running.value = true
  failed.value = []
  assigned.value = null
  done.value = 0
  total.value = targets.length
  const one = async (m: Member) => {
    const uid = newId()
    const { response } = await api.PUT('/api/checklists/{uid}/', { params: { path: { uid } }, body: { template: props.template, archer: m.user_id } })
    return response.ok
  }
  failed.value = await eachInTurn(targets, one, (n) => (done.value = n))
  assigned.value = targets.length - failed.value.length
  running.value = false
  chosen.value = new Set(failed.value.map((m) => m.user_id))
  const lists = await load(() => api.GET('/api/checklists/', { params: { query: { template: props.template } } }))
  if ('data' in lists) open.value = openListArchers(lists.data, props.template)
}
const assignChosen = () => assign(archers.value!.filter((a) => chosen.value.has(a.user_id)))
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'checklists', params: { team } }" class="web-muted small web-back">{{ t('web.backToChecklists') }}</RouterLink>
    <h1>{{ t('checklist.assign') }}</h1>
    <div v-if="template" class="web-muted">{{ template.name }}</div>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="archers === null" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="archers.length === 0" class="web-muted">{{ t('web.noArchers') }}</p>
  <template v-else>
    <table class="web-table web-assign">
      <thead>
        <tr>
          <th class="pick">
            <IonCheckbox :checked="allChosen" :disabled="running" :aria-label="t('web.chooseAll')" @ion-change="toggleAll($event.detail.checked)" />
          </th>
          <th>{{ t('web.archerColumn') }}</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="a in archers" :key="a.user_id">
          <td class="pick">
            <IonCheckbox :checked="chosen.has(a.user_id)" :disabled="running" :aria-label="a.name" @ion-change="toggle(a.user_id, $event.detail.checked)" />
          </td>
          <td>{{ a.name }}</td>
          <td class="web-muted small">{{ open.has(a.user_id) ? t('web.hasOpenList') : '' }}</td>
        </tr>
      </tbody>
    </table>
    <div class="d-flex align-items-center gap-3 mt-3">
      <IonButton :disabled="running || chosen.size === 0" @click="assignChosen">{{ t('web.assignTo', { n: chosen.size }, chosen.size) }}</IonButton>
      <span v-if="running" class="web-muted" role="status">{{ t('web.assigning', { done, total }) }}</span>
      <span v-else-if="assigned !== null" role="status">{{ t('web.assigned', { n: assigned }, assigned) }}</span>
    </div>
    <div v-if="failed.length && !running" class="text-danger mt-2" role="alert">
      {{ t('web.assignFailed', { names: failed.map((m) => m.name).join(', ') }) }}
      <IonButton size="small" fill="outline" class="ms-2" @click="assign(failed)">{{ t('web.tryAgain') }}</IonButton>
    </div>
    <p class="web-muted small mt-3">{{ t('web.assignHint') }}</p>
  </template>
</template>

<style scoped>
.web-assign {
  max-width: 640px;
}
.web-assign .pick {
  width: 48px;
}
</style>
