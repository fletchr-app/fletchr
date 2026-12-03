<script setup lang="ts">
import { IonButton, IonCheckbox } from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRouter } from 'vue-router'

import type { components } from '@/lib/api-types'
import { canHaveLists } from '@/lib/checklist'
import { homeworkText, usualLastDay } from '@/lib/homework-form'
import { dayKey } from '@/lib/schedule'
import { newId } from '@/lib/uuid'

import HomeworkFormFields from '../HomeworkFormFields.vue'
import { useLeaveGuard } from '../leave-guard'
import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

type Member = components['schemas']['Member']

// Giving homework to archers of a team (#177), in one request.
const props = defineProps<{ team: number }>()
const { t } = useI18n()
const router = useRouter()
const { api } = useWebAuth()

const archers = ref<Member[] | null>(null)
const chosen = ref(new Set<number>())
const error = ref<string | null>(null)
void load(() => api.GET('/api/teams/{team_id}/members/', { params: { path: { team_id: props.team } } })).then((r) => {
  if ('error' in r) return void (error.value = r.error)
  archers.value = r.data.filter(canHaveLists).sort((a, b) => a.name.localeCompare(b.name))
  // Everyone to begin with, except coaches who also shoot (as in the app).
  chosen.value = new Set(archers.value.filter((m) => m.role === 'archer').map((m) => m.user_id))
})
const allChosen = computed(() => !!archers.value?.length && chosen.value.size === archers.value.length)
function toggle(id: number, on: boolean) {
  const next = new Set(chosen.value)
  if (on) next.add(id)
  else next.delete(id)
  chosen.value = next
}
function toggleAll(on: boolean) {
  if (on !== allChosen.value) chosen.value = new Set(on ? archers.value!.map((m) => m.user_id) : [])
}

const draft = ref({ title: '', description: '', link: '', due_on: '' })
const perWeek = ref(0)
const today = () => dayKey(new Date().toISOString())
watch(perWeek, (n) => {
  if (n && !draft.value.due_on) draft.value.due_on = usualLastDay(today())
})

// The ids are made once, so a second try after a lost answer does not give it twice.
const group = newId()
const uids = new Map<number, string>()
const uidFor = (archer: number) => uids.get(archer) ?? uids.set(archer, newId()).get(archer)!
const busy = ref(false)
let given = false

async function give() {
  const startsOn = today()
  const { body, problem } = homeworkText(draft.value, startsOn, perWeek.value > 0)
  if (!body) return void (error.value = t(problem))
  if (!chosen.value.size) return void (error.value = t('homework.needArcher'))
  busy.value = true
  error.value = null
  const r = await load(() =>
    api.PUT('/api/homework/groups/{group}/', {
      params: { path: { group } },
      body: { ...body, team: props.team, starts_on: startsOn, per_week: perWeek.value || null, archers: [...chosen.value].map((archer) => ({ uid: uidFor(archer), archer })) },
    }),
  )
  busy.value = false
  if ('error' in r) return void (error.value = r.error)
  given = true
  await router.replace({ name: 'homework-group', params: { team: props.team, group } })
}

useLeaveGuard(
  () => !given && [draft.value.title, draft.value.description, draft.value.link].some((x) => x.trim()),
  () => t('webHomework.notGiven'),
)
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'homework', params: { team } }" class="web-muted small web-back">{{ t('webHomework.back') }}</RouterLink>
    <h1>{{ t('homework.new') }}</h1>
  </header>
  <p v-if="archers === null && !error" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="archers?.length === 0" class="web-muted">{{ t('web.noArchers') }}</p>
  <form v-else-if="archers" class="web-homework" @submit.prevent="give">
    <div class="web-form mt-0">
      <HomeworkFormFields v-model="draft" :repeating="perWeek > 0">
        <label class="web-field">
          {{ t('homework.howOften') }}
          <select v-model="perWeek">
            <option :value="0">{{ t('homework.once') }}</option>
            <option v-for="n in 6" :key="n" :value="n">{{ n }}</option>
            <option :value="7">{{ t('homework.daily') }}</option>
          </select>
        </label>
      </HomeworkFormFields>
      <div class="d-flex align-items-center gap-3 web-button-row">
        <IonButton type="submit" :disabled="busy">{{ t('homework.give') }}</IonButton>
      </div>
      <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
      <p class="web-muted small m-0">{{ t('webHomework.giveHint') }}</p>
    </div>
    <table class="web-table">
      <thead>
        <tr>
          <th class="pick"><IonCheckbox :checked="allChosen" :disabled="busy" :aria-label="t('web.chooseAll')" @ion-change="toggleAll($event.detail.checked)" /></th>
          <th>{{ t('homework.for') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="a in archers" :key="a.user_id">
          <td class="pick"><IonCheckbox :checked="chosen.has(a.user_id)" :disabled="busy" :aria-label="a.name" @ion-change="toggle(a.user_id, $event.detail.checked)" /></td>
          <td>{{ a.name }}</td>
        </tr>
      </tbody>
    </table>
  </form>
  <div v-else class="text-danger" role="alert">{{ error }}</div>
</template>

<style scoped>
.web-homework {
  display: grid;
  grid-template-columns: minmax(0, 560px) minmax(240px, 360px);
  gap: 40px;
  align-items: start;
}
.pick {
  width: 48px;
}
</style>
