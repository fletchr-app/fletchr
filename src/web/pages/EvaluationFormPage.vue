<script setup lang="ts">
import { alertController } from '@ionic/vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { onBeforeRouteLeave, useRouter } from 'vue-router'

import EvaluationFormEditor from '@/components/EvaluationFormEditor.vue'
import StarterPicker from '@/components/StarterPicker.vue'
import { errorMessage } from '@/lib/errors'
import { type Criterion, formBody, type FormDraft, formDraftOf, formDraftOfStarter, formSignature, type FormStarter } from '@/lib/evaluation'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

// Create or edit an evaluation form. A new one starts empty or from a form that ships with Fletchr. Saving a change makes a
// new version on the server; evaluations made before keep theirs.
// Leaving with unsaved changes asks first (in the page and when the tab is closed or reloaded).
const props = defineProps<{ team: number; template?: number }>()
const { t } = useI18n()
const router = useRouter()
const { api } = useWebAuth()

const draft = ref<FormDraft | null>(null)
const saved = ref('')
const busy = ref(false)
const error = ref<string | null>(null)
const loadError = ref<string | null>(null)
const dirty = computed(() => draft.value !== null && formSignature(draft.value) !== saved.value)

// A new form: first the choice, then the editor.
const starters = ref<FormStarter[] | null>(null)
const startersError = ref<string | null>(null)
const offers = computed(() => starters.value?.map((s) => ({ ...s, summary: t('starters.formSummary', { n: s.criteria.length, scale: s.scale }) })) ?? null)
if (props.template === undefined) {
  void load(() => api.GET('/api/evaluation-starters/')).then((r) => {
    if ('error' in r) startersError.value = r.error
    else starters.value = r.data.map((s) => ({ ...s, criteria: s.criteria as Criterion[] }))
  })
}
function start(key: string | null) {
  const starter = starters.value?.find((s) => s.key === key)
  draft.value = starter ? formDraftOfStarter(starter) : formDraftOf()
  saved.value = formSignature(formDraftOf())
}

if (props.template !== undefined) {
  void load(() => api.GET('/api/evaluation-templates/{id}/', { params: { path: { id: props.template! } } })).then((r) => {
    if ('error' in r) return void (loadError.value = r.error)
    draft.value = formDraftOf({ ...r.data, criteria: r.data.criteria as Criterion[] })
    saved.value = formSignature(draft.value)
  })
}

const back = () => router.push({ name: 'evaluations', params: { team: props.team } })

async function save() {
  const d = draft.value!
  busy.value = true
  error.value = null
  const body = formBody(d)
  const r = await load(() =>
    d.id === null
      ? api.POST('/api/teams/{team_id}/evaluation-templates/', { params: { path: { team_id: props.team } }, body })
      : api.PUT('/api/evaluation-templates/{id}/', { params: { path: { id: d.id } }, body }),
  )
  busy.value = false
  if ('error' in r) return void (error.value = r.error)
  saved.value = formSignature(d)
  await back()
}

async function confirm(header: string, message: string, button: string, role: 'destructive' | 'confirm') {
  const alert = await alertController.create({ header, message, buttons: [{ text: t('common.cancel'), role: 'cancel' }, { text: button, role }] })
  await alert.present()
  return (await alert.onDidDismiss()).role === role
}

async function remove() {
  const id = draft.value?.id
  if (id == null || !(await confirm(t('evaluations.deleteFormHeader'), t('evaluations.deleteFormMessage'), t('common.delete'), 'destructive'))) return
  error.value = null
  const { response, error: failure } = await api.DELETE('/api/evaluation-templates/{id}/', { params: { path: { id } } }).catch(() => ({ response: null, error: null }))
  // Refused when evaluations were made with the form (409): the server says so.
  if (!response?.ok) return void (error.value = response ? errorMessage(failure) : t('common.nothingDeleted'))
  saved.value = formSignature(draft.value!)
  await back()
}

onBeforeRouteLeave(async () => !dirty.value || (await confirm(t('web.unsavedHeader'), t('web.unsavedFormMessage'), t('checklist.discard'), 'destructive')))
const warnOnClose = (e: BeforeUnloadEvent) => {
  if (dirty.value) e.preventDefault()
}
onMounted(() => window.addEventListener('beforeunload', warnOnClose))
onBeforeUnmount(() => window.removeEventListener('beforeunload', warnOnClose))
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'evaluations', params: { team } }" class="web-muted small web-back">{{ t('web.backToEvaluations') }}</RouterLink>
    <h1>{{ template === undefined ? t('evaluations.newForm') : (draft?.name || t('evaluations.form')) }}</h1>
  </header>
  <div v-if="loadError" class="text-danger" role="alert">{{ loadError }}</div>
  <StarterPicker v-else-if="!draft && template === undefined" class="web-starters" :starters="offers" :loading="!starters && !startersError" :error="startersError" @pick="start" />
  <p v-else-if="!draft" class="web-muted">{{ t('common.loading') }}</p>
  <template v-else>
    <EvaluationFormEditor v-model="draft" :busy="busy" @save="save" @discard="back" @delete="remove">
      <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
      <div v-if="draft.id !== null" class="faint small">{{ t('evaluations.versionHint') }}</div>
    </EvaluationFormEditor>
  </template>
</template>
