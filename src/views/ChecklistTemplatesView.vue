<script setup lang="ts">
import { alertController, IonButton, IonSelect, IonSelectOption } from '@ionic/vue'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import ErrorText from '@/components/ErrorText.vue'
import FormField from '@/components/FormField.vue'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { type ChecklistTemplate, type EditorSection, fromEditor, itemCount, KINDS, moved, newItem, newSection, PROFILE_FIELDS, toEditor } from '@/lib/checklist'
import { errorMessage } from '@/lib/errors'

// The checklists of a team: coaches build them (sections with items to tick, choose or fill in) and assign them to archers on
// the archer's page. A list keeps the template as it was when it was assigned (specs/design/checklists-and-badges.md).
const { t } = useI18n()
const route = useRoute()
const { api } = useAuth()
const teamId = Number(route.params.id)

const templates = useRemote(async () => (await api.GET('/api/teams/{team_id}/checklist-templates/', { params: { path: { team_id: teamId } } })).data ?? null)
const editing = ref<{ id: number | null; name: string; description: string; sections: EditorSection[] } | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)

function edit(template: ChecklistTemplate) {
  error.value = null
  editing.value = { id: template.id, name: template.name, description: template.description ?? '', sections: toEditor(template.sections) }
}
function create() {
  error.value = null
  editing.value = { id: null, name: '', description: '', sections: [newSection()] }
}
// "New checklist" from the team page opens the empty editor straight away.
if (route.query.new === '1') create()
const moveSection = (i: number, to: number) => (editing.value!.sections = moved(editing.value!.sections, i, to))
function moveItem(s: EditorSection, i: number, to: number) {
  s.items = moved(s.items, i, to)
}

async function save() {
  const e = editing.value!
  busy.value = true
  error.value = null
  const body = { name: e.name, description: e.description, sections: fromEditor(e.sections) }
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
      <template v-if="!editing">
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
      <template v-else>
        <FormField v-model="editing.name" :label="$t('checklist.name')" capitalize="sentences" />
        <FormField v-model="editing.description" :label="$t('checklist.description')" capitalize="sentences" multiline />
        <div v-for="(s, si) in editing.sections" :key="s.key ?? `new-${si}`" class="d-flex flex-column gap-2 section">
          <FormField v-model="s.title" :label="$t('checklist.sectionTitle')" capitalize="sentences" />
          <FormField v-model="s.text" :label="$t('checklist.sectionText')" capitalize="sentences" multiline />
          <div v-for="(item, ii) in s.items" :key="item.key ?? `new-${si}-${ii}`" class="d-flex flex-column gap-2 item">
            <FormField v-model="item.title" :label="$t('checklist.itemTitle')" capitalize="sentences" />
            <IonSelect v-model="item.kind" :label="$t('checklist.kind')" label-placement="stacked" fill="outline" interface="action-sheet" :cancel-text="$t('common.cancel')">
              <IonSelectOption v-for="k in [...KINDS, 'profile']" :key="k" :value="k">{{ $t(`checklist.kinds.${k}`) }}</IonSelectOption>
            </IonSelect>
            <FormField v-if="item.kind === 'choice'" v-model="item.options" :label="$t('checklist.options')" :placeholder="$t('checklist.optionsHint')" />
            <IonSelect v-if="item.kind === 'profile'" v-model="item.field" :label="$t('checklist.field')" label-placement="stacked" fill="outline" interface="action-sheet" :cancel-text="$t('common.cancel')">
              <IonSelectOption v-for="f in PROFILE_FIELDS" :key="f" :value="f">{{ $t(`checklist.fields.${f}`) }}</IonSelectOption>
            </IonSelect>
            <FormField v-model="item.description" :label="$t('checklist.itemDescription')" capitalize="sentences" multiline />
            <div class="d-flex gap-2">
              <IonButton fill="clear" size="small" class="m-0" :disabled="ii === 0" @click="moveItem(s, ii, ii - 1)">{{ $t('evaluations.up') }}</IonButton>
              <IonButton fill="clear" size="small" class="m-0" :disabled="ii === s.items.length - 1" @click="moveItem(s, ii, ii + 1)">{{ $t('evaluations.down') }}</IonButton>
              <IonButton fill="clear" size="small" class="m-0" color="danger" @click="s.items.splice(ii, 1)">{{ $t('checklist.removeItem') }}</IonButton>
            </div>
          </div>
          <IonButton fill="outline" size="small" @click="s.items.push(newItem())">{{ $t('checklist.addItem') }}</IonButton>
          <div class="d-flex gap-2">
            <IonButton fill="clear" size="small" class="m-0" :disabled="si === 0" @click="moveSection(si, si - 1)">{{ $t('checklist.sectionUp') }}</IonButton>
            <IonButton fill="clear" size="small" class="m-0" :disabled="si === editing.sections.length - 1" @click="moveSection(si, si + 1)">{{ $t('checklist.sectionDown') }}</IonButton>
            <IonButton fill="clear" size="small" class="m-0" color="danger" @click="editing.sections.splice(si, 1)">{{ $t('checklist.removeSection') }}</IonButton>
          </div>
        </div>
        <AppButton secondary @click="editing.sections.push(newSection())">{{ $t('checklist.addSection') }}</AppButton>
        <ErrorText :message="error" />
        <AppButton :busy="busy" @click="save">{{ $t('common.save') }}</AppButton>
        <AppButton secondary @click="editing = null">{{ $t('common.cancel') }}</AppButton>
        <AppButton v-if="editing.id !== null" secondary @click="remove">{{ $t('checklist.deleteTemplate') }}</AppButton>
      </template>
    </div>
  </AppPage>
</template>

<style scoped>
.section {
  padding: 12px;
  border: 1px solid color-mix(in srgb, currentcolor 20%, transparent);
  border-radius: 12px;
}
.item {
  padding-bottom: 12px;
  border-bottom: 1px solid color-mix(in srgb, currentcolor 15%, transparent);
}
.flex-none {
  flex: none;
}
</style>
