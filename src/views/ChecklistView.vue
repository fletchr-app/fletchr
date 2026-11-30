<script setup lang="ts">
import { actionSheetController, alertController, IonButton, IonIcon } from '@ionic/vue'
import { checkmarkCircle, ellipseOutline } from 'ionicons/icons'
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import ErrorText from '@/components/ErrorText.vue'
import FormField from '@/components/FormField.vue'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { type Checklist, type ChecklistItem, entriesByItem, isAnswered, progressOf } from '@/lib/checklist'
import { errorMessage } from '@/lib/errors'

// One list of an archer. Their coaches tick items, pick or type answers and write per section what they noticed and what to
// work on; the archer reads it. Every answer shows who gave it and when. Online for now (offline ticking: stage 2 of the plan).
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { api, userId } = useAuth()
const uid = route.params.uid as string

const list = useRemote(async () => (await api.GET('/api/checklists/{uid}/', { params: { path: { uid } } })).data ?? null)
const error = ref<string | null>(null)
const busy = ref(false)
// Whoever reads somebody else's list is one of their coaches (the server shows lists to nobody else).
const canWrite = computed(() => !!list.data.value && String(list.data.value.archer) !== userId.value)
const answers = computed(() => (list.data.value ? entriesByItem(list.data.value) : new Map()))
const notes = computed(() => new Map((list.data.value?.notes ?? []).map((n) => [n.section, n])))
const progress = computed(() => (list.data.value ? progressOf(list.data.value) : null))

async function send(run: () => Promise<{ data?: Checklist; error?: unknown }>) {
  error.value = null
  busy.value = true
  try {
    const result = await run()
    if (result.data) list.data.value = result.data
    else error.value = errorMessage(result.error)
  } catch {
    error.value = t('common.serverNotReachable')
  }
  busy.value = false
}
const put = (item: string, body: { done: boolean; value: string }) =>
  send(() => api.PUT('/api/checklists/{uid}/entries/{item}/', { params: { path: { uid, item } }, body: { ticked_at: new Date().toISOString(), ...body } }))

const optionLabel = (item: ChecklistItem, option: string) => (item.field ? t(`checklist.hand.${option}`) : option)

async function answer(item: ChecklistItem) {
  if (!canWrite.value || busy.value) return
  const current = answers.value.get(item.key)
  if (item.kind === 'tick') return put(item.key, { done: !current?.done, value: '' })
  if (item.kind === 'choice') {
    const sheet = await actionSheetController.create({
      header: item.title,
      buttons: [
        ...(item.options ?? []).map((o) => ({ text: optionLabel(item, o), handler: () => void put(item.key, { done: true, value: o }) })),
        ...(current ? [{ text: t('checklist.clear'), role: 'destructive', handler: () => void put(item.key, { done: false, value: '' }) }] : []),
        { text: t('common.cancel'), role: 'cancel' },
      ],
    })
    return sheet.present()
  }
  const alert = await alertController.create({
    header: item.title,
    inputs: [{ name: 'value', value: current?.value ?? '', attributes: { maxlength: 100 } }],
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      { text: t('common.save'), handler: (data: { value: string }) => void put(item.key, { done: false, value: data.value.trim() }) },
    ],
  })
  await alert.present()
  alert.querySelector('input')?.focus()
}

// The texts of a section as typed, saved with the section's button. A text being typed survives a tick elsewhere on the list.
const drafts = reactive<Record<string, { remarks: string; work_on: string }>>({})
const changed = (section: string) => {
  const d = drafts[section]
  const n = notes.value.get(section)
  return !!d && (d.remarks !== (n?.remarks ?? '') || d.work_on !== (n?.work_on ?? ''))
}
watch(
  () => list.data.value,
  (l) => {
    for (const s of l?.sections ?? []) {
      if (changed(s.key)) continue
      const n = notes.value.get(s.key)
      drafts[s.key] = { remarks: n?.remarks ?? '', work_on: n?.work_on ?? '' }
    }
  },
  { immediate: true },
)
const saveNote = (section: string) => send(() => api.PUT('/api/checklists/{uid}/notes/{section}/', { params: { path: { uid, section } }, body: drafts[section]! }))

const finish = (finished: boolean) => send(() => api.PATCH('/api/checklists/{uid}/', { params: { path: { uid } }, body: { finished } }))

async function remove() {
  const alert = await alertController.create({
    header: t('checklist.removeListHeader'),
    message: t('checklist.removeListMessage'),
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      {
        text: t('common.delete'),
        role: 'destructive',
        handler: async () => {
          const { response } = await api.DELETE('/api/checklists/{uid}/', { params: { path: { uid } } }).catch(() => ({ response: null }))
          if (response?.ok) router.back()
          else error.value = t('common.nothingDeleted')
        },
      },
    ],
  })
  await alert.present()
}

const shortDate = (iso: string) => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
function shown(item: ChecklistItem) {
  const a = answers.value.get(item.key)
  return a?.value ? optionLabel(item, a.value) : ''
}
</script>

<template>
  <AppPage :title="list.data.value?.name ?? $t('checklist.title')">
    <div class="screen">
      <ErrorText :message="list.error.value" />
      <div v-if="list.loading.value && !list.data.value">{{ $t('common.loading') }}</div>
      <template v-if="list.data.value">
        <div class="muted">
          {{ list.data.value.archer_name }} · {{ $t('checklist.progress', { done: progress!.done, total: progress!.total }) }}
          <template v-if="list.data.value.finished_at"> · {{ $t('checklist.finishedOn', { date: shortDate(list.data.value.finished_at) }) }}</template>
        </div>
        <div v-if="list.data.value.description" class="text-pre">{{ list.data.value.description }}</div>
        <ErrorText :message="error" />

        <div v-for="s in list.data.value.sections" :key="s.key" class="d-flex flex-column gap-2">
          <h2 class="h5 m-0 mt-2">{{ s.title }}</h2>
          <div v-if="s.text" class="muted text-pre">{{ s.text }}</div>
          <button v-for="item in s.items" :key="item.key" type="button" class="item" :disabled="!canWrite" @click="answer(item)">
            <IonIcon :icon="isAnswered(answers.get(item.key)) ? checkmarkCircle : ellipseOutline" :color="isAnswered(answers.get(item.key)) ? 'success' : 'medium'" class="tick" />
            <span class="flex-grow-1 text-start">
              <span class="d-block">{{ item.title }}<template v-if="shown(item)">: <strong>{{ shown(item) }}</strong></template></span>
              <span v-if="item.description" class="d-block faint text-pre">{{ item.description }}</span>
              <span v-if="answers.get(item.key)" class="d-block faint">
                {{ answers.get(item.key)!.ticked_by_name || $t('checklist.formerCoach') }} · {{ shortDate(answers.get(item.key)!.ticked_at) }}
              </span>
            </span>
          </button>
          <template v-if="canWrite && drafts[s.key]">
            <FormField v-model="drafts[s.key]!.remarks" :label="$t('checklist.remarks')" capitalize="sentences" multiline />
            <FormField v-model="drafts[s.key]!.work_on" :label="$t('checklist.workOn')" capitalize="sentences" multiline />
            <IonButton v-if="changed(s.key)" size="small" :disabled="busy" @click="saveNote(s.key)">{{ $t('common.save') }}</IonButton>
          </template>
          <template v-else-if="notes.get(s.key)">
            <div v-if="notes.get(s.key)!.remarks"><span class="fw-semibold">{{ $t('checklist.remarks') }}:</span> <span class="text-pre">{{ notes.get(s.key)!.remarks }}</span></div>
            <div v-if="notes.get(s.key)!.work_on"><span class="fw-semibold">{{ $t('checklist.workOn') }}:</span> <span class="text-pre">{{ notes.get(s.key)!.work_on }}</span></div>
          </template>
        </div>

        <template v-if="canWrite">
          <AppButton v-if="!list.data.value.finished_at" :busy="busy" @click="finish(true)">{{ $t('checklist.finish') }}</AppButton>
          <AppButton v-else secondary :busy="busy" @click="finish(false)">{{ $t('checklist.reopen') }}</AppButton>
          <AppButton secondary @click="remove">{{ $t('checklist.removeList') }}</AppButton>
        </template>
      </template>
    </div>
  </AppPage>
</template>

<style scoped>
.item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 10px 4px;
  background: none;
  border: none;
  border-bottom: 1px solid color-mix(in srgb, currentcolor 12%, transparent);
  color: inherit;
  font: inherit;
}
.item:disabled {
  opacity: 1;
}
.tick {
  font-size: 1.5rem;
  flex: none;
}
</style>
