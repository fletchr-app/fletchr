<script setup lang="ts">
import { actionSheetController, IonIcon, IonItem, IonLabel, IonList, IonNote } from '@ionic/vue'
import { add as addIcon } from 'ionicons/icons'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import ErrorText from '@/components/ErrorText.vue'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { type ChecklistTemplate, progressOf } from '@/lib/checklist'
import { errorMessage } from '@/lib/errors'
import { newId } from '@/lib/uuid'

// The checklists of an archer on their profile: each with its progress. Their coaches assign a new one from a template of a
// team in which they coach the archer (the teams of the coach notes); the archer only reads.
const props = defineProps<{ archer: number; canAssign: boolean }>()
const { t } = useI18n()
const router = useRouter()
const { api } = useAuth()

const lists = useRemote(async () => (await api.GET('/api/checklists/', { params: { query: { archer: props.archer } } })).data ?? null)
const error = ref<string | null>(null)

async function templates(): Promise<ChecklistTemplate[]> {
  const teams = (await api.GET('/api/notes/teams/', { params: { query: { archer: props.archer } } })).data ?? []
  const all = await Promise.all(teams.map(async (team) => (await api.GET('/api/teams/{team_id}/checklist-templates/', { params: { path: { team_id: team.id } } })).data ?? []))
  return all.flat()
}

async function assign() {
  error.value = null
  let choices: ChecklistTemplate[]
  try {
    choices = await templates()
  } catch {
    error.value = t('common.serverNotReachable')
    return
  }
  if (choices.length === 0) return void (error.value = t('checklist.noTemplatesToAssign'))
  const sheet = await actionSheetController.create({
    header: t('checklist.assign'),
    buttons: [...choices.map((c) => ({ text: c.name, handler: () => void create(c) })), { text: t('common.cancel'), role: 'cancel' }],
  })
  await sheet.present()
}

async function create(template: ChecklistTemplate) {
  const uid = newId()
  try {
    const { data, error: failure } = await api.PUT('/api/checklists/{uid}/', { params: { path: { uid } }, body: { template: template.id, archer: props.archer } })
    if (!data) return void (error.value = errorMessage(failure))
    lists.reload()
    void router.push(`/checklists/${data.uid}`)
  } catch {
    error.value = t('common.serverNotReachable')
  }
}
</script>

<template>
  <div v-if="canAssign || lists.data.value?.length" class="d-flex flex-column gap-2">
    <div class="d-flex align-items-center justify-content-between">
      <h2 class="h5 m-0">{{ $t('checklist.listsTitle') }}</h2>
      <button v-if="canAssign" type="button" class="section-icon" :aria-label="$t('checklist.assign')" @click="assign"><IonIcon :icon="addIcon" /></button>
    </div>
    <ErrorText :message="lists.error.value ?? error" />
    <IonList v-if="lists.data.value?.length" inset class="m-0">
      <IonItem v-for="l in lists.data.value" :key="l.uid" :router-link="`/checklists/${l.uid}`" detail lines="full">
        <IonLabel>{{ l.name }}</IonLabel>
        <IonNote slot="end">{{ l.finished_at ? $t('checklist.finished') : $t('checklist.progress', progressOf(l)) }}</IonNote>
      </IonItem>
    </IonList>
    <div v-else-if="lists.data.value" class="muted">{{ $t('checklist.none') }}</div>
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
