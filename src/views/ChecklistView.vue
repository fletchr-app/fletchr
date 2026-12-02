<script setup lang="ts">
import { actionSheetController, alertController, IonButton, IonIcon, onIonViewWillEnter } from '@ionic/vue'
import { checkmarkCircle, ellipseOutline } from 'ionicons/icons'
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import BadgeIcon from '@/components/BadgeIcon.vue'
import ChecklistPdfRow from '@/components/ChecklistPdfRow.vue'
import ErrorText from '@/components/ErrorText.vue'
import FormField from '@/components/FormField.vue'
import { useAuth } from '@/composables/useAuth'
import { useChecklists } from '@/composables/useChecklists'
import type { Badge } from '@/lib/badges'
import { type ChecklistItem, isAnswered, progressOf } from '@/lib/checklist'
import { errorMessage } from '@/lib/errors'
import type { ShownEntry } from '@/lib/checklist-store'

// One list of an archer. Their coaches tick items, pick or type answers and write per section what they noticed and what to
// work on; the archer reads it. Every answer shows who gave it and when. It works without a connection: the list is the copy
// on the phone and every change goes up from a queue (useChecklists); only removing the list needs the server.
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { api, userId } = useAuth()
const checklists = useChecklists()
const uid = route.params.uid as string

const list = checklists.list(uid)
const checked = ref(false)
async function refresh() {
  await checklists.refreshList(uid)
  checked.value = true
}
onIonViewWillEnter(() => void refresh())
const error = ref<string | null>(null)
// The club's PDF, in the phone's viewer; kept on the phone after the first time.
const opening = ref(false)
async function openPdf() {
  if (!list.value?.pdf) return
  opening.value = true
  error.value = await checklists.openPdf(list.value.pdf)
  opening.value = false
}
// Whoever reads somebody else's list is one of their coaches (the server shows lists to nobody else).
const canWrite = computed(() => !!list.value && String(list.value.archer) !== userId.value)
const answers = computed(() => new Map<string, ShownEntry>((list.value?.entries ?? []).map((e) => [e.item, e])))
const notes = computed(() => new Map((list.value?.notes ?? []).map((n) => [n.section, n])))
const progress = computed(() => (list.value ? progressOf(list.value) : null))

// A complete list whose template has a badge offers it to the coach, when the archer does not have it yet (#194). The coach
// decides; awarding needs the server, so without a connection nothing is offered. The template is read from the server, not
// from the copy on the phone, which may be older than the badge.
const complete = computed(() => !!progress.value && progress.value.total > 0 && progress.value.done === progress.value.total)
const templateId = computed(() => list.value?.template ?? null)
const offer = ref<Badge | null>(null)
const awarding = ref(false)
watch(
  [complete, templateId, canWrite],
  async ([done, template, coach]) => {
    offer.value = null
    if (!done || template === null || !coach || !list.value) return
    const archer = list.value.archer
    try {
      const badge = (await api.GET('/api/checklist-templates/{id}/', { params: { path: { id: template } } })).data?.badge
      if (badge == null) return
      const r = await api.GET('/api/people/{user_id}/awardable-badges/', { params: { path: { user_id: archer } } })
      const found = r.data?.find((b) => b.id === badge)
      offer.value = found && !found.holders.includes(archer) ? found : null
    } catch {
      /* offline: nothing offered */
    }
  },
  { immediate: true },
)
async function award() {
  const b = offer.value
  if (!b || !list.value) return
  awarding.value = true
  error.value = null
  try {
    const { response, error: e } = await api.PUT('/api/badges/{id}/awards/{user_id}/', { params: { path: { id: b.id, user_id: list.value.archer } } })
    if (response.ok) offer.value = null
    else error.value = errorMessage(e)
  } catch {
    error.value = t('common.serverNotReachable')
  }
  awarding.value = false
}

const put = (item: string, body: { done: boolean; value: string }) => checklists.tick(uid, item, body.done, body.value)

const optionLabel = (item: ChecklistItem, option: string) => (item.field ? t(`checklist.hand.${option}`) : option)

async function answer(item: ChecklistItem) {
  if (!canWrite.value) return
  const current = answers.value.get(item.key)
  if (item.kind === 'tick') return put(item.key, { done: !current?.done, value: '' })
  if (item.kind === 'choice') {
    const sheet = await actionSheetController.create({
      header: item.title,
      buttons: [
        ...(item.options ?? []).map((o) => ({ text: optionLabel(item, o), handler: () => put(item.key, { done: true, value: o }) })),
        ...(current ? [{ text: t('checklist.clear'), role: 'destructive', handler: () => put(item.key, { done: false, value: '' }) }] : []),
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
      { text: t('common.save'), handler: (data: { value: string }) => put(item.key, { done: false, value: data.value.trim() }) },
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
  list,
  (l) => {
    for (const s of l?.sections ?? []) {
      if (changed(s.key)) continue
      const n = notes.value.get(s.key)
      drafts[s.key] = { remarks: n?.remarks ?? '', work_on: n?.work_on ?? '' }
    }
  },
  { immediate: true },
)
function saveNote(section: string) {
  const d = drafts[section]!
  d.remarks = d.remarks.trim()
  d.work_on = d.work_on.trim()
  checklists.note(uid, section, d.remarks, d.work_on)
}

const finish = (finished: boolean) => checklists.finish(uid, finished)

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
          if (response?.ok) {
            checklists.forget(uid)
            router.back()
          } else error.value = response ? t('common.nothingDeleted') : t('checklist.removeOnline')
        },
      },
    ],
  })
  await alert.present()
}

const shortDate = (iso: string) => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
function who(a: ShownEntry) {
  if (a.waiting) return `${t('checklist.you')} · ${shortDate(a.ticked_at)} · ${t('checklist.notSent')}`
  return `${a.ticked_by_name || t('checklist.formerCoach')} · ${shortDate(a.ticked_at)}`
}
function shown(item: ChecklistItem) {
  const a = answers.value.get(item.key)
  return a?.value ? optionLabel(item, a.value) : ''
}
</script>

<template>
  <AppPage :title="list?.name ?? $t('checklist.title')">
    <div class="screen">
      <div v-if="checklists.offline.value && list" class="muted">{{ $t('checklist.fromPhone') }}</div>
      <div v-if="!list && !checked">{{ $t('common.loading') }}</div>
      <div v-else-if="!list" class="muted">{{ checklists.offline.value ? $t('common.serverNotReachable') : $t('checklist.notFound') }}</div>
      <template v-if="list">
        <div class="muted">
          {{ list.archer_name }} · {{ $t('checklist.progress', { done: progress!.done, total: progress!.total }) }}
          <template v-if="list.finished_at"> · {{ $t('checklist.finishedOn', { date: shortDate(list.finished_at) }) }}</template>
        </div>
        <div v-if="list.description" class="text-pre">{{ list.description }}</div>
        <ChecklistPdfRow v-if="list.pdf" :pdf="list.pdf" :busy="opening" @open="openPdf" />
        <ErrorText :message="error" />

        <div v-for="s in list.sections" :key="s.key" class="d-flex flex-column gap-2">
          <h2 class="h5 m-0 mt-2">{{ s.title }}</h2>
          <div v-if="s.text" class="muted text-pre">{{ s.text }}</div>
          <button v-for="item in s.items" :key="item.key" type="button" class="item" :disabled="!canWrite" @click="answer(item)">
            <IonIcon :icon="isAnswered(answers.get(item.key)) ? checkmarkCircle : ellipseOutline" :color="isAnswered(answers.get(item.key)) ? 'success' : 'medium'" class="tick" />
            <span class="flex-grow-1 text-start">
              <span class="d-block">{{ item.title }}<template v-if="shown(item)">: <strong>{{ shown(item) }}</strong></template></span>
              <span v-if="item.description" class="d-block faint text-pre">{{ item.description }}</span>
              <span v-if="answers.get(item.key)" class="d-block faint">{{ who(answers.get(item.key)!) }}</span>
            </span>
          </button>
          <template v-if="canWrite && drafts[s.key]">
            <FormField v-model="drafts[s.key]!.remarks" :label="$t('checklist.remarks')" capitalize="sentences" multiline />
            <FormField v-model="drafts[s.key]!.work_on" :label="$t('checklist.workOn')" capitalize="sentences" multiline />
            <IonButton v-if="changed(s.key)" size="small" @click="saveNote(s.key)">{{ $t('common.save') }}</IonButton>
          </template>
          <template v-else-if="notes.get(s.key)">
            <div v-if="notes.get(s.key)!.remarks"><span class="fw-semibold">{{ $t('checklist.remarks') }}:</span> <span class="text-pre">{{ notes.get(s.key)!.remarks }}</span></div>
            <div v-if="notes.get(s.key)!.work_on"><span class="fw-semibold">{{ $t('checklist.workOn') }}:</span> <span class="text-pre">{{ notes.get(s.key)!.work_on }}</span></div>
          </template>
        </div>

        <div v-if="offer" class="d-flex flex-column gap-2 offer">
          <div class="d-flex align-items-center gap-3">
            <BadgeIcon :icon="offer.icon" :color="offer.color" :name="offer.name" :size="40" />
            <div class="flex-grow-1 min-w-0">{{ $t('badges.offer', { name: offer.name }) }}</div>
          </div>
          <IonButton class="m-0 align-self-end" :disabled="awarding" @click="award">{{ $t('badges.awardShort') }}</IonButton>
        </div>
        <template v-if="canWrite">
          <AppButton v-if="!list.finished_at" @click="finish(true)">{{ $t('checklist.finish') }}</AppButton>
          <AppButton v-else secondary @click="finish(false)">{{ $t('checklist.reopen') }}</AppButton>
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
.offer {
  padding: 12px;
  border: 1px solid var(--chart-border);
  border-radius: 12px;
}
.item:disabled {
  opacity: 1;
}
.tick {
  font-size: 1.5rem;
  flex: none;
}
</style>
