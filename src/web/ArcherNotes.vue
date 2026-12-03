<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'

import DrawnPicture from '@/components/DrawnPicture.vue'
import type { components } from '@/lib/api-types'
import { drawnShapes } from '@/lib/media-notes'
import { noteHistory, noteTime, NO_FILTER, timeAbout } from '@/lib/note-history'
import { clock } from '@/lib/player'
import { dayKey, eventTitle } from '@/lib/schedule'
import { fallbackTitle } from '@/lib/session-card'
import { newId } from '@/lib/uuid'

import { confirm } from './confirm'
import { load } from './load'
import type { Note, NoteDraft } from './note-draft'
import NoteFields from './NoteFields.vue'
import { useWebAuth } from './useWebAuth'

type Session = components['schemas']['SessionSummary']

// The notes about one archer this coach may read, from all teams they share, and writing new ones in this team (#207). Made anew
// for each archer (`key` in NotesPage), so a half-written note never ends up with another one.
const props = defineProps<{ team: number; archer: number; name: string }>()
const { t, locale } = useI18n()
const { api, coachedTeams } = useWebAuth()

const notes = ref<Note[] | null>(null)
const sessions = ref<Session[]>([])
const error = ref<string | null>(null)
const busy = ref(false)

async function loadNotes() {
  const r = await load(() => api.GET('/api/notes/', { params: { query: { archer: props.archer } } }))
  if ('error' in r) error.value = r.error
  else notes.value = r.data
}
void loadNotes()
// Only for the names in the filter: without them the dates of the notes do.
void load(() => api.GET('/api/sessions/', { params: { query: { owner: props.archer } } })).then((r) => 'data' in r && (sessions.value = r.data))

const date = (iso: string) => new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })
const named = (title: { key: string } | { text: string }) => ('key' in title ? t(title.key) : title.text)

const filter = ref({ ...NO_FILTER })
const shown = computed(() => noteHistory(notes.value ?? [], filter.value))
const filtered = computed(() => Object.values(filter.value).some(Boolean))
/** The sessions that have notes, newest first. */
const choices = computed(() => {
  const found = new Map<string, { id: string; at: string; label: string }>()
  for (const n of noteHistory(notes.value ?? [])) {
    if (!n.session || found.has(n.session)) continue
    const s = sessions.value.find((x) => x.id === n.session)
    const at = s?.started_at ?? noteTime(n)
    const title = s ? s.title || named(fallbackTitle({ type: s.type ?? '', event: s.event_info ?? null })) : ''
    found.set(n.session, { id: n.session, at, label: [date(at), title].filter(Boolean).join(' · ') })
  }
  return [...found.values()].sort((a, b) => b.at.localeCompare(a.at))
})

const LABELS = { private: 'notes.labelPrivate', coach_only: 'notes.labelCoachOnly', shared: 'notes.labelShared' } as const
function meta(n: Note): string {
  const otherTeam = n.team && n.team !== props.team ? coachedTeams.value?.find((x) => x.id === n.team)?.name : ''
  return [date(noteTime(n)), n.author_name, t(LABELS[n.visibility ?? 'coach_only']), otherTeam].filter(Boolean).join(' · ')
}
function about(n: Note): string {
  const parts = []
  if (n.event_info) {
    const title = eventTitle(n.event_info as Parameters<typeof eventTitle>[0])
    parts.push(t('event.linked', { name: title.startsWith('event.kind.') ? t(title) : title, date: date(n.event_info.start) }))
  }
  if (n.session) parts.push(choices.value.find((c) => c.id === n.session)?.label ?? t('notes.aboutSession'))
  if (n.frame !== null && n.frame !== undefined) parts.push(t('notes.frameLink', { n: n.frame + 1, time: clock((n.time_ms ?? 0) / 1000) }))
  return parts.join(' · ')
}

// A new note. Its id is made here, so a second try after a lost answer does not write it twice.
const today = () => dayKey(new Date().toISOString())
const blank = (): NoteDraft => ({ body: '', visibility: 'coach_only' })
const draft = ref(blank())
const day = ref(today())
let uid = newId()

async function add() {
  const body = draft.value.body.trim()
  if (!body) return void (error.value = t('notes.noteEmpty'))
  busy.value = true
  error.value = null
  const at = timeAbout(day.value, today())
  const r = await load(() =>
    api.PUT('/api/notes/{uid}/', { params: { path: { uid } }, body: { archer: props.archer, team: props.team, body, visibility: draft.value.visibility, ...(at ? { at } : {}) } }),
  )
  busy.value = false
  if ('error' in r) return void (error.value = r.error)
  uid = newId()
  draft.value = blank()
  day.value = today()
  filter.value = { ...NO_FILTER } // the new note is in the list
  await loadNotes()
}

// One note at a time is changed, in its place.
const editing = ref<Note | null>(null)
const change = ref(blank())
function edit(n: Note) {
  editing.value = n
  change.value = { body: n.body ?? '', visibility: n.visibility ?? 'coach_only' }
}
async function save() {
  const { id } = editing.value!
  busy.value = true
  error.value = null
  const r = await load(() => api.PATCH('/api/notes/{id}/', { params: { path: { id } }, body: change.value }))
  busy.value = false
  if ('error' in r) return void (error.value = r.error)
  editing.value = null
  await loadNotes()
}
async function remove(n: Note) {
  if (!(await confirm(t('webNotes.deleteHeader'), t('webNotes.deleteMessage', { name: props.name, date: date(noteTime(n)) }), t('common.delete'), 'destructive'))) return
  error.value = null
  const { response } = await api.DELETE('/api/notes/{id}/', { params: { path: { id: n.id } } }).catch(() => ({ response: null }))
  if (!response?.ok) return void (error.value = t('common.nothingDeleted'))
  await loadNotes()
}

const dirty = computed(
  () => !!draft.value.body.trim() || (!!editing.value && (change.value.body !== (editing.value.body ?? '') || change.value.visibility !== editing.value.visibility)),
)
const mayLeave = async () => !dirty.value || (await confirm(t('web.unsavedHeader'), t('webNotes.unsavedMessage'), t('checklist.discard'), 'destructive'))
onBeforeRouteLeave(mayLeave)
onBeforeRouteUpdate(mayLeave)
const warnOnClose = (e: BeforeUnloadEvent) => {
  if (dirty.value) e.preventDefault()
}
onMounted(() => window.addEventListener('beforeunload', warnOnClose))
onBeforeUnmount(() => window.removeEventListener('beforeunload', warnOnClose))
</script>

<template>
  <h2 class="h5 m-0">{{ name }}</h2>
  <form class="web-form" @submit.prevent="add">
    <NoteFields v-model="draft" :label="t('notes.newNote')">
      <label class="web-field">
        {{ t('notes.aboutTime') }}
        <input v-model="day" type="date" :max="today()" />
      </label>
      <IonButton type="submit" :disabled="busy">{{ t('notes.add') }}</IonButton>
    </NoteFields>
  </form>
  <div v-if="error" class="text-danger mt-2" role="alert">{{ error }}</div>

  <section class="web-section">
    <p v-if="notes === null && !error" class="web-muted">{{ t('common.loading') }}</p>
    <p v-else-if="notes?.length === 0" class="web-muted">{{ t('webNotes.none') }}</p>
    <template v-else-if="notes">
      <div class="web-form-row mb-2">
        <label v-if="choices.length" class="web-field">
          {{ t('webNotes.session') }}
          <select v-model="filter.session">
            <option value="">{{ t('webNotes.allSessions') }}</option>
            <option v-for="c in choices" :key="c.id" :value="c.id">{{ c.label }}</option>
          </select>
        </label>
        <label class="web-field">{{ t('webNotes.from') }}<input v-model="filter.from" type="date" /></label>
        <label class="web-field">{{ t('webNotes.to') }}<input v-model="filter.to" type="date" /></label>
        <IonButton v-if="filtered" fill="clear" @click="filter = { ...NO_FILTER }">{{ t('webNotes.showAll') }}</IonButton>
      </div>
      <p v-if="shown.length === 0" class="web-muted">{{ t('webNotes.noneFiltered') }}</p>
      <article v-for="n in shown" :key="n.id" class="web-note">
        <div class="small web-muted">{{ meta(n) }}</div>
        <form v-if="editing?.id === n.id" class="web-form" @submit.prevent="save">
          <NoteFields v-model="change" :label="t('notes.note')">
            <IonButton type="submit" :disabled="busy">{{ t('common.save') }}</IonButton>
            <IonButton fill="outline" :disabled="busy" @click="editing = null">{{ t('common.cancel') }}</IonButton>
          </NoteFields>
        </form>
        <template v-else>
          <div v-if="n.body" class="web-note-body">{{ n.body }}</div>
          <div v-else-if="n.drawing" class="web-muted">{{ t('notes.drawingOnly') }}</div>
          <div v-if="about(n)" class="small web-muted">{{ about(n) }}</div>
          <a v-if="n.picture" :href="n.picture.file_url" target="_blank" rel="noopener" class="web-note-picture">
            <!-- A drawing on a clip belongs to its frame, not to the thumbnail. -->
            <DrawnPicture :src="n.picture.thumbnail_url" :width="n.picture.width" :height="n.picture.height" :shapes="n.picture.kind === 'photo' ? drawnShapes([n]) : []" />
          </a>
          <div v-if="!editing" class="web-note-actions">
            <button v-if="n.can_edit" type="button" class="web-action web-link-button" @click="edit(n)">{{ t('notes.edit') }}</button>
            <button v-if="n.can_delete" type="button" class="web-action web-link-button" @click="remove(n)">{{ t('common.delete') }}</button>
          </div>
        </template>
      </article>
    </template>
  </section>
</template>

<style scoped>
.web-form-row > ion-button {
  flex: none;
  margin: 0;
}
.web-note {
  padding: 10px 0;
  border-bottom: 1px solid var(--ion-color-step-150, rgba(127, 127, 127, 0.25));
}
.web-note-body {
  white-space: pre-line;
}
.web-note-picture {
  display: block;
  width: 260px;
  margin-top: 6px;
}
.web-note-actions {
  margin-top: 4px;
}
.web-note-actions > :first-child {
  margin-left: 0;
}
</style>
