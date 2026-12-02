<script setup lang="ts">
import { alertController, IonButton } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import ChecklistPdfRow from '@/components/ChecklistPdfRow.vue'
import ChecklistTemplateEditor from '@/components/ChecklistTemplateEditor.vue'
import ErrorText from '@/components/ErrorText.vue'
import StarterPicker from '@/components/StarterPicker.vue'
import { useAuth } from '@/composables/useAuth'
import { useChecklists } from '@/composables/useChecklists'
import { useRemote } from '@/composables/useRemote'
import { type ChecklistDocument, type ChecklistStarter, type ChecklistTemplate, draftBody, draftOf, draftOfStarter, itemCount, type TemplateDraft } from '@/lib/checklist'
import { errorMessage } from '@/lib/errors'

// The checklists of a team: coaches build them (sections with items to tick, choose or fill in) and assign them to archers on
// the archer's page. A list keeps the template as it was when it was assigned (specs/design/checklists-and-badges.md).
// The editor itself is shared with the browser (ChecklistTemplateEditor).
const { t } = useI18n()
const route = useRoute()
const { api } = useAuth()
const teamId = Number(route.params.id)

const badges = useRemote(async () => (await api.GET('/api/teams/{team_id}/badges/', { params: { path: { team_id: teamId } } })).data ?? null)
const templates = useRemote(async () => (await api.GET('/api/teams/{team_id}/checklist-templates/', { params: { path: { team_id: teamId } } })).data ?? null)
const editing = ref<TemplateDraft | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)
// A new checklist starts with the choice: empty or one that ships with Fletchr (#202).
const picking = ref(false)
const starters = ref<ChecklistStarter[] | null>(null)
const startersError = ref<string | null>(null)
const offers = computed(() => starters.value?.map((s) => ({ ...s, summary: t('checklist.summary', { sections: s.sections.length, items: itemCount(s.sections) }) })) ?? null)

function edit(template: ChecklistTemplate) {
  error.value = null
  editing.value = draftOf(template)
  pdf.value = template.pdf
}

// The club's PDF on the template: changed at once, apart from saving (only on a saved one), opened in the phone's viewer.
const checklists = useChecklists()
const pdf = ref<ChecklistDocument | null>(null)
const pdfBusy = ref(false)
async function pdfCall(call: () => Promise<{ data?: ChecklistTemplate; error?: unknown }>) {
  pdfBusy.value = true
  error.value = null
  try {
    const r = await call()
    if (r.data) {
      pdf.value = r.data.pdf
      templates.reload()
    } else error.value = errorMessage(r.error)
  } catch {
    error.value = t('common.serverNotReachable')
  }
  pdfBusy.value = false
}
function uploadPdf(file: File) {
  const id = editing.value?.id
  if (id == null) return
  const form = new FormData()
  form.append('file', file, file.name)
  void pdfCall(() => api.POST('/api/checklist-templates/{id}/pdf/', { params: { path: { id } }, body: { file: '' }, bodySerializer: () => form }))
}
function removePdf() {
  const id = editing.value?.id
  if (id != null) void pdfCall(() => api.DELETE('/api/checklist-templates/{id}/pdf/', { params: { path: { id } } }))
}
async function openPdf() {
  if (!pdf.value) return
  pdfBusy.value = true
  error.value = await checklists.openPdf(pdf.value)
  pdfBusy.value = false
}
async function create() {
  error.value = null
  picking.value = true
  if (starters.value) return
  startersError.value = null
  try {
    const r = await api.GET('/api/checklist-starters/')
    if (r.data) starters.value = r.data
    else startersError.value = errorMessage(r.error)
  } catch {
    startersError.value = t('common.serverNotReachable')
  }
}
function start(key: string | null) {
  const starter = starters.value?.find((s) => s.key === key)
  editing.value = starter ? draftOfStarter(starter) : draftOf()
  pdf.value = null
  picking.value = false
}
// "New checklist" from the team page starts with the choice straight away.
if (route.query.new === '1') void create()

async function save() {
  const e = editing.value!
  busy.value = true
  error.value = null
  const body = draftBody(e)
  try {
    const result =
      e.id === null
        ? await api.POST('/api/teams/{team_id}/checklist-templates/', { params: { path: { team_id: teamId } }, body })
        : await api.PUT('/api/checklist-templates/{id}/', { params: { path: { id: e.id } }, body })
    if (result.data) {
      editing.value = null
      templates.reload()
    } else error.value = errorMessage(result.error)
  } catch {
    error.value = t('common.serverNotReachable')
  }
  busy.value = false
}

async function remove() {
  const id = editing.value?.id
  if (id == null) return
  const alert = await alertController.create({
    header: t('checklist.deleteHeader'),
    message: t('checklist.deleteMessage'),
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      {
        text: t('common.delete'),
        role: 'destructive',
        handler: async () => {
          const { response } = await api.DELETE('/api/checklist-templates/{id}/', { params: { path: { id } } }).catch(() => ({ response: null }))
          if (response?.ok) {
            editing.value = null
            templates.reload()
          } else error.value = t('common.nothingDeleted')
        },
      },
    ],
  })
  await alert.present()
}
</script>

<template>
  <AppPage :title="$t('checklist.templatesTitle')">
    <div class="screen">
      <ErrorText :message="templates.error.value" />
      <template v-if="picking">
        <StarterPicker :starters="offers" :loading="!starters && !startersError" :error="startersError" @pick="start" />
        <AppButton secondary @click="picking = false">{{ $t('common.cancel') }}</AppButton>
      </template>
      <template v-else-if="!editing">
        <div v-if="templates.loading.value && !templates.data.value">{{ $t('common.loading') }}</div>
        <div v-for="tpl in templates.data.value" :key="tpl.id" class="d-flex align-items-center justify-content-between gap-2">
          <div>
            <div class="fw-semibold">{{ tpl.name }}</div>
            <div class="faint">{{ $t('checklist.summary', { sections: tpl.sections.length, items: itemCount(tpl.sections) }) }}</div>
          </div>
          <div class="d-flex gap-1 flex-none">
            <IonButton fill="clear" size="small" :router-link="`/team/${teamId}/checklists/${tpl.id}/grid`">{{ $t('checklist.grid') }}</IonButton>
            <IonButton fill="outline" size="small" @click="edit(tpl)">{{ $t('notes.edit') }}</IonButton>
          </div>
        </div>
        <div v-if="templates.data.value?.length === 0" class="muted">{{ $t('checklist.noTemplates') }}</div>
        <AppButton @click="create">{{ $t('checklist.newTemplate') }}</AppButton>
        <div class="faint">{{ $t('checklist.copyHint') }}</div>
      </template>
      <ChecklistTemplateEditor v-else v-model="editing" :busy="busy" :badges="badges.data.value ?? []" @save="save" @discard="editing = null" @delete="remove">
        <ChecklistPdfRow :pdf="pdf" editable :saved="editing.id !== null" :busy="pdfBusy" @pick="uploadPdf" @remove="removePdf" @open="openPdf" />
        <ErrorText :message="error" />
      </ChecklistTemplateEditor>
    </div>
  </AppPage>
</template>

<style scoped>
.flex-none {
  flex: none;
}
</style>
