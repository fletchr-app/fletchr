<script setup lang="ts">
import { alertController } from '@ionic/vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { onBeforeRouteLeave, useRouter } from 'vue-router'

import ChecklistPdfRow from '@/components/ChecklistPdfRow.vue'
import ChecklistTemplateEditor from '@/components/ChecklistTemplateEditor.vue'
import StarterPicker from '@/components/StarterPicker.vue'
import type { Badge } from '@/lib/badges'
import { type ChecklistDocument, type ChecklistStarter, draftBody, draftOf, draftOfStarter, draftSignature, itemCount, type TemplateDraft } from '@/lib/checklist'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

// Create or edit a checklist template, with the shared editor in two columns. A new one starts empty or from a checklist
// that ships with Fletchr. Leaving with unsaved changes asks first (in the page and when the tab is closed or reloaded).
const props = defineProps<{ team: number; template?: number }>()
const { t } = useI18n()
const router = useRouter()
const { api } = useWebAuth()

const draft = ref<TemplateDraft | null>(null)
const saved = ref('')
const busy = ref(false)
const error = ref<string | null>(null)
const loadError = ref<string | null>(null)
const dirty = computed(() => draft.value !== null && draftSignature(draft.value) !== saved.value)

// A new checklist: first the choice, then the editor.
const starters = ref<ChecklistStarter[] | null>(null)
const startersError = ref<string | null>(null)
const offers = computed(() => starters.value?.map((s) => ({ ...s, summary: t('checklist.summary', { sections: s.sections.length, items: itemCount(s.sections) }) })) ?? null)
if (props.template === undefined) {
  void load(() => api.GET('/api/checklist-starters/')).then((r) => {
    if ('error' in r) startersError.value = r.error
    else starters.value = r.data
  })
}
function start(key: string | null) {
  const starter = starters.value?.find((s) => s.key === key)
  draft.value = starter ? draftOfStarter(starter) : draftOf()
  saved.value = draftSignature(draftOf())
}

if (props.template !== undefined) {
  void load(() => api.GET('/api/checklist-templates/{id}/', { params: { path: { id: props.template! } } })).then((r) => {
    if ('error' in r) return void (loadError.value = r.error)
    draft.value = draftOf(r.data)
    saved.value = draftSignature(draft.value)
    pdf.value = r.data.pdf
  })
}

// The club's PDF: changed at once, apart from saving the template (only on a saved one).
const pdf = ref<ChecklistDocument | null>(null)
const pdfBusy = ref(false)
async function uploadPdf(file: File) {
  const id = draft.value?.id
  if (id == null) return
  const form = new FormData()
  form.append('file', file, file.name)
  pdfBusy.value = true
  error.value = null
  const r = await load(() => api.POST('/api/checklist-templates/{id}/pdf/', { params: { path: { id } }, body: { file: '' }, bodySerializer: () => form }))
  pdfBusy.value = false
  if ('error' in r) error.value = r.error
  else pdf.value = r.data.pdf
}
async function removePdf() {
  const id = draft.value?.id
  if (id == null) return
  pdfBusy.value = true
  error.value = null
  const r = await load(() => api.DELETE('/api/checklist-templates/{id}/pdf/', { params: { path: { id } } }))
  pdfBusy.value = false
  if ('error' in r) error.value = r.error
  else pdf.value = r.data?.pdf ?? null
}
// The name links to the file in a new tab. The link opens for an hour, so it is fetched again every 45 minutes.
const freshLink = setInterval(async () => {
  const id = draft.value?.id
  if (id == null || !pdf.value) return
  const r = await load(() => api.GET('/api/checklist-templates/{id}/', { params: { path: { id } } }))
  if ('data' in r) pdf.value = r.data.pdf
}, 45 * 60_000)
onBeforeUnmount(() => clearInterval(freshLink))

// The team's badges, to choose one a complete list offers; without them the choice is not shown and a set badge is kept.
const badges = ref<Badge[]>([])
void load(() => api.GET('/api/teams/{team_id}/badges/', { params: { path: { team_id: props.team } } })).then((r) => {
  if ('data' in r) badges.value = r.data
})

const back = () => router.push({ name: 'checklists', params: { team: props.team } })

async function save() {
  const d = draft.value!
  busy.value = true
  error.value = null
  const body = draftBody(d)
  const r = await load(() =>
    d.id === null
      ? api.POST('/api/teams/{team_id}/checklist-templates/', { params: { path: { team_id: props.team } }, body })
      : api.PUT('/api/checklist-templates/{id}/', { params: { path: { id: d.id } }, body }),
  )
  busy.value = false
  if ('error' in r) return void (error.value = r.error)
  saved.value = draftSignature(d)
  await back()
}

async function confirm(header: string, message: string, button: string, role: 'destructive' | 'confirm') {
  const alert = await alertController.create({ header, message, buttons: [{ text: t('common.cancel'), role: 'cancel' }, { text: button, role }] })
  await alert.present()
  return (await alert.onDidDismiss()).role === role
}

async function remove() {
  const id = draft.value?.id
  if (id == null || !(await confirm(t('checklist.deleteHeader'), t('checklist.deleteMessage'), t('common.delete'), 'destructive'))) return
  const { response } = await api.DELETE('/api/checklist-templates/{id}/', { params: { path: { id } } }).catch(() => ({ response: null }))
  if (!response?.ok) return void (error.value = t('common.nothingDeleted'))
  saved.value = draftSignature(draft.value!)
  await back()
}

onBeforeRouteLeave(async () => !dirty.value || (await confirm(t('web.unsavedHeader'), t('web.unsavedMessage'), t('checklist.discard'), 'destructive')))
const warnOnClose = (e: BeforeUnloadEvent) => {
  if (dirty.value) e.preventDefault()
}
onMounted(() => window.addEventListener('beforeunload', warnOnClose))
onBeforeUnmount(() => window.removeEventListener('beforeunload', warnOnClose))
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'checklists', params: { team } }" class="web-muted small web-back">{{ t('web.backToChecklists') }}</RouterLink>
    <h1>{{ template === undefined ? t('checklist.newTemplate') : (draft?.name || t('checklist.title')) }}</h1>
  </header>
  <div v-if="loadError" class="text-danger" role="alert">{{ loadError }}</div>
  <StarterPicker v-else-if="!draft && template === undefined" class="web-starters" :starters="offers" :loading="!starters && !startersError" :error="startersError" @pick="start" />
  <p v-else-if="!draft" class="web-muted">{{ t('common.loading') }}</p>
  <ChecklistTemplateEditor v-else v-model="draft" columns :busy="busy" :badges="badges" @save="save" @discard="back" @delete="remove">
    <ChecklistPdfRow :pdf="pdf" editable :saved="draft.id !== null" :busy="pdfBusy" link @pick="uploadPdf" @remove="removePdf" />
    <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  </ChecklistTemplateEditor>
</template>
