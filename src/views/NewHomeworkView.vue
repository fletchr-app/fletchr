<script setup lang="ts">
import { IonCheckbox, IonItem, IonList } from '@ionic/vue'
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import ChipGroup from '@/components/ChipGroup.vue'
import ErrorText from '@/components/ErrorText.vue'
import HomeworkFields from '@/components/HomeworkFields.vue'
import { useHomework, useToday } from '@/composables/useHomework'
import { useScheduleCache } from '@/composables/useScheduleCache'
import { addDays } from '@/lib/homework'
import { homeworkText } from '@/lib/homework-form'

// Giving homework: to one archer (from their page) or to archers of a team. Works without a connection: the archers come from the
// copy of the team on the phone, and the homework goes up from a queue.
const { t } = useI18n()
const { query } = useRoute()
const router = useRouter()
const cache = useScheduleCache()
const { give } = useHomework()
const today = useToday()
const archer = query.archer ? Number(query.archer) : null
const name = String(query.name ?? '')

// The team it belongs to: given, or for one archer those in which you coach them.
const teams = ref<{ id: number; name: string }[] | null>(null)
const team = ref(String(query.team ?? ''))
if (archer !== null)
  void cache.writableTeams(archer).then((found) => {
    teams.value = found ?? []
    team.value = String(teams.value[0]?.id ?? '')
  })

const members = computed(() =>
  (cache.state.value.members[team.value] ?? []).filter((m) => (archer === null ? m.role === 'archer' || m.also_shoots : m.user_id === archer)).sort((a, b) => a.name.localeCompare(b.name)),
)
// Everyone to begin with, except coaches who also shoot.
const choice = reactive<Record<number, boolean>>({})
const isChosen = (m: (typeof members.value)[number]) => archer !== null || (choice[m.user_id] ?? m.role === 'archer')
const chosen = computed(() => members.value.filter(isChosen))
const all = computed(() => members.value.length > 0 && chosen.value.length === members.value.length)
function toggleAll(on: boolean) {
  if (on !== all.value) for (const m of members.value) choice[m.user_id] = on
}

const draft = ref({ title: '', description: '', link: '', due_on: '' })
const often = ref('0')
const options = computed(() => [
  { value: '0', label: t('homework.once') },
  ...[1, 2, 3, 4, 5, 6].map((n) => ({ value: String(n), label: String(n) })),
  { value: '7', label: t('homework.daily') },
])
const FOUR_WEEKS = 27 // the last day of the fourth week
watch(often, (n) => {
  if (n !== '0' && !draft.value.due_on) draft.value.due_on = addDays(today.value, FOUR_WEEKS)
})

const error = ref<string | null>(null)
function save() {
  const perWeek = Number(often.value) || null
  const { body, problem } = homeworkText(draft.value, today.value, !!perWeek)
  if (!body) return void (error.value = t(problem))
  // The copy of the team may be older than an archer who just joined.
  const archers = archer !== null && !chosen.value.length ? [{ archer, name, managed: false }] : chosen.value.map((m) => ({ archer: m.user_id, name: m.name, managed: m.managed }))
  if (!archers.length) return void (error.value = t('homework.needArcher'))
  give({ ...body, team: Number(team.value), starts_on: today.value, per_week: perWeek }, archers)
  router.back()
}
</script>

<template>
  <AppPage :title="$t('homework.new')">
    <div class="screen">
      <div v-if="archer !== null && name" class="muted">{{ name }}</div>
      <ErrorText v-if="teams?.length === 0" :message="$t('homework.noTeam')" />
      <ChipGroup v-if="teams && teams.length > 1" v-model="team" :label="$t('homework.team')" :options="teams.map((x) => ({ value: String(x.id), label: x.name }))" />
      <HomeworkFields v-model="draft" :repeating="often !== '0'">
        <ChipGroup v-model="often" :label="$t('homework.howOften')" :options="options" />
      </HomeworkFields>
      <template v-if="archer === null">
        <div class="fw-semibold">{{ $t('homework.for') }}</div>
        <IonList inset class="m-0">
          <IonItem lines="full">
            <IonCheckbox :checked="all" justify="start" label-placement="end" @ion-change="toggleAll($event.detail.checked)">{{ $t('homework.all') }}</IonCheckbox>
          </IonItem>
          <IonItem v-for="m in members" :key="m.user_id" lines="full">
            <IonCheckbox :checked="isChosen(m)" justify="start" label-placement="end" @ion-change="choice[m.user_id] = $event.detail.checked">{{ m.name }}</IonCheckbox>
          </IonItem>
        </IonList>
      </template>
      <ErrorText :message="error" />
      <AppButton :disabled="!team" @click="save">{{ $t('homework.give') }}</AppButton>
    </div>
  </AppPage>
</template>
