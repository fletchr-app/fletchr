<script setup lang="ts">
import { actionSheetController, IonIcon, IonItem, IonLabel, IonList, IonNote } from '@ionic/vue'
import { add as addIcon } from 'ionicons/icons'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import ErrorText from '@/components/ErrorText.vue'
import { useAuth } from '@/composables/useAuth'
import { useChecklists } from '@/composables/useChecklists'
import { useScheduleCache } from '@/composables/useScheduleCache'
import { type ChecklistTemplate, progressOf } from '@/lib/checklist'

// The checklists of an archer on their profile: each with its progress. Their coaches assign a new one from a template of a
// team in which they coach the archer (the teams of the coach notes); the archer only reads. Read from the copy on the
// phone and assigned through its queue, so it works at the range without reception (useChecklists).
const props = defineProps<{ archer: number; archerName: string; canAssign: boolean }>()
const { t } = useI18n()
const router = useRouter()
const { api } = useAuth()
const checklists = useChecklists()
const cache = useScheduleCache()

const lists = checklists.listsOf(props.archer)
const error = ref<string | null>(null)
void checklists.refreshArcher(props.archer)

/** The templates of the teams in which you coach this archer; without a connection those on the phone. */
async function templates(): Promise<ChecklistTemplate[]> {
  const teams = (await cache.writableTeams(props.archer)) ?? []
  try {
    const all = await Promise.all(teams.map(async (team) => (await api.GET('/api/teams/{team_id}/checklist-templates/', { params: { path: { team_id: team.id } } })).data ?? []))
    return all.flat()
  } catch {
    const ids = new Set(teams.map((team) => team.id))
    return checklists.templates.value.filter((c) => ids.has(c.team))
  }
}

async function assign() {
  error.value = null
  const choices = await templates()
  if (choices.length === 0) return void (error.value = t('checklist.noTemplatesToAssign'))
  const sheet = await actionSheetController.create({
    header: t('checklist.assign'),
    buttons: [...choices.map((c) => ({ text: c.name, handler: () => void router.push(`/checklists/${checklists.assign(c, props.archer, props.archerName)}`) })), { text: t('common.cancel'), role: 'cancel' }],
  })
  await sheet.present()
}
</script>

<template>
  <div v-if="canAssign || lists.length" class="d-flex flex-column gap-2">
    <div class="d-flex align-items-center justify-content-between">
      <h2 class="h5 m-0">{{ $t('checklist.listsTitle') }}</h2>
      <button v-if="canAssign" type="button" class="section-icon" :aria-label="$t('checklist.assign')" @click="assign"><IonIcon :icon="addIcon" /></button>
    </div>
    <ErrorText :message="error" />
    <IonList v-if="lists.length" inset class="m-0">
      <IonItem v-for="l in lists" :key="l.uid" :router-link="`/checklists/${l.uid}`" detail lines="full">
        <IonLabel>{{ l.name }}</IonLabel>
        <IonNote slot="end">{{ l.finished_at ? $t('checklist.finished') : $t('checklist.progress', progressOf(l)) }}</IonNote>
      </IonItem>
    </IonList>
    <div v-else class="muted">{{ $t('checklist.none') }}</div>
  </div>
</template>

<style scoped>
.section-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 32px;
  margin-right: -6px;
  font-size: 22px;
  color: var(--ion-color-primary);
  background: none;
  border: none;
}
</style>
