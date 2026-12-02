<script setup lang="ts">
import { IonButton, IonIcon } from '@ionic/vue'
import { chevronBack, chevronForward } from 'ionicons/icons'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { addMonths, dayPart, daysOf, firstWeekday, monthGrid, rangeOf } from '@/lib/calendar'
import { type AgendaItem, dayKey, type EventKind, eventTitle, fromLocalInput, newEventTimes, toLocalInput } from '@/lib/schedule'

import { confirm } from '../confirm'
import { load } from '../load'
import { scheduleApi } from '../schedule-api'
import { useWebAuth } from '../useWebAuth'

// The schedule of a team as a month (#204): every training written in its days, in this browser's time. A click on one opens it on
// the right (open, move, cancel; a one-off also changed or deleted), a click on a free spot of a day adds a one-off there.
// Trainings of a slot are rows on the server only once something is done to them.
const props = defineProps<{ team: number }>()
const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const { api, coachedTeams } = useWebAuth()
const { putEvent, addEvent, deleteEvent } = scheduleApi()

const thisTeam = computed(() => coachedTeams.value?.find((x) => x.id === props.team) ?? null)
const today = dayKey(new Date().toISOString())
const queryMonth = typeof route.query.month === 'string' && /^\d{4}-\d{2}$/.test(route.query.month) ? route.query.month : null
const month = ref(queryMonth ?? today.slice(0, 7))
const grid = computed(() => monthGrid(month.value, firstWeekday(locale.value)))
const weeks = computed(() => Array.from({ length: grid.value.length / 7 }, (_, i) => grid.value.slice(i * 7, i * 7 + 7)))
const at = (day: string) => new Date(`${day}T12:00`)
const title = computed(() => at(`${month.value}-01`).toLocaleDateString(locale.value, { month: 'long', year: 'numeric' }))
const weekdays = computed(() => grid.value.slice(0, 7).map((day) => at(day).toLocaleDateString(locale.value, { weekday: 'short' })))

const items = ref<AgendaItem[] | null>(null)
const error = ref<string | null>(null)
let request = 0
async function loadAgenda() {
  const mine = ++request
  const result = await load(() => api.GET('/api/events/agenda/', { params: { query: { team: props.team, ...rangeOf(grid.value) } } }))
  if (mine !== request) return // the month changed meanwhile
  if ('error' in result) error.value = result.error
  else {
    error.value = null
    items.value = result.data
    // The open training follows the new answer (a virtual occurrence got a row and an id, or is gone).
    if (selected.value) selected.value = result.data.find((i) => sameTraining(i, selected.value!)) ?? null
  }
}
const sameTraining = (a: AgendaItem, b: AgendaItem) => a.id === b.id || (!!a.slot && a.slot === b.slot && a.date === b.date)
const byDay = computed(() => {
  const days = new Map<string, AgendaItem[]>()
  for (const item of [...(items.value ?? [])].sort((a, b) => a.start.localeCompare(b.start))) {
    for (const day of daysOf(item)) days.set(day, [...(days.get(day) ?? []), item])
  }
  return days
})

function shift(step: number) {
  month.value = step === 0 ? today.slice(0, 7) : addMonths(month.value, step)
  void router.replace({ query: { ...route.query, month: month.value } })
}

const clock = (iso: string) => new Date(iso).toLocaleTimeString(locale.value, { hour: '2-digit', minute: '2-digit' })
function times(item: AgendaItem, day: string): string {
  const part = dayPart(item, day)
  if (part === 'span') return `${clock(item.start)}–${clock(item.end)}`
  if (part === 'from') return t('schedule.fromTime', { time: clock(item.start) })
  if (part === 'to') return t('schedule.toTime', { time: clock(item.end) })
  return t('schedule.allDay')
}
const name = (item: AgendaItem) => {
  const key = eventTitle(item)
  return key.startsWith('event.kind.') ? t(key) : key
}
const longDate = (iso: string) => new Date(iso).toLocaleString(locale.value, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' })
const ownZone = Intl.DateTimeFormat().resolvedOptions().timeZone

// The panel on the right: one training, or a new one-off.
const selected = ref<AgendaItem | null>(null)
const panel = ref<'' | 'item' | 'edit' | 'new'>('')
const panelError = ref<string | null>(null)
const busy = ref(false)
const draft = ref({ kind: 'competition' as EventKind, name: '', start: '', end: '', location: '' })
const KINDS: EventKind[] = ['training', 'competition', 'camp']
const isOneOff = (item: AgendaItem) => !item.slot

function select(item: AgendaItem) {
  selected.value = item
  panel.value = 'item'
  panelError.value = null
}
function close() {
  panel.value = ''
  selected.value = null
  panelError.value = null
}
function addOn(day: string) {
  selected.value = null
  const times = newEventTimes(new Date(), day)
  draft.value = { kind: 'competition', name: '', start: times.start, end: times.end, location: '' }
  panel.value = 'new'
  panelError.value = null
}
function startEdit(item: AgendaItem) {
  draft.value = { kind: item.kind, name: item.name, start: toLocalInput(item.start), end: toLocalInput(item.end), location: item.location }
  panel.value = 'edit'
  panelError.value = null
}

/** Run a write; on success load the month again and show `next` in the panel. */
async function write(call: () => Promise<{ ok: true } | { ok: false; message: string }>, next: '' | 'item') {
  panelError.value = null
  busy.value = true
  const result = await call()
  busy.value = false
  if (!result.ok) return void (panelError.value = result.message)
  if (next === '') close()
  else panel.value = next
  await loadAgenda()
}
function spanOf() {
  const [s, e] = [fromLocalInput(draft.value.start), fromLocalInput(draft.value.end)]
  if (!s || !e || e <= s) {
    panelError.value = t('schedule.endAfterStart')
    return null
  }
  return { start: s, end: e }
}
async function saveEdit() {
  const item = selected.value
  const span = spanOf()
  if (!item || !span) return
  const extra = isOneOff(item) ? { kind: draft.value.kind, name: draft.value.name.trim() } : {}
  await write(() => putEvent(item, { ...span, location: draft.value.location.trim(), ...extra }), 'item')
}
async function saveNew() {
  const span = spanOf()
  if (!span) return
  await write(() => addEvent(props.team, { kind: draft.value.kind, name: draft.value.name.trim(), location: draft.value.location.trim(), ...span }), '')
}
async function toggleCancel(item: AgendaItem) {
  if (!item.cancelled && !(await confirm(t('schedule.cancel'), t('webSchedule.cancelMessage', { name: name(item), date: longDate(item.start) }), t('schedule.cancel'), 'destructive'))) return
  await write(() => putEvent(item, { cancelled: !item.cancelled }), 'item')
}
async function remove(item: AgendaItem) {
  if (!(await confirm(t('webSchedule.deleteEvent'), t('webSchedule.deleteEventMessage', { name: name(item), date: longDate(item.start) }), t('common.delete'), 'destructive'))) return
  await write(() => deleteEvent(item.id), '')
}
/** The training page needs a row: an occurrence nobody touched is made one first. */
async function openPage(item: AgendaItem) {
  let id = item.id
  if (item.virtual) {
    busy.value = true
    const result = await putEvent(item)
    busy.value = false
    if (!result.ok) return void (panelError.value = result.message)
    id = result.data.id
  }
  void router.push({ name: 'event', params: { team: props.team, event: id }, query: { month: month.value } })
}

watch(
  () => props.team,
  () => {
    items.value = null
    close()
    void loadAgenda()
  },
)
watch(month, () => void loadAgenda(), { immediate: true })
</script>

<template>
  <header class="web-page-head d-flex align-items-center gap-3 flex-wrap">
    <div class="flex-grow-1">
      <h1>{{ t('schedule.agenda') }}</h1>
      <div class="web-muted">{{ thisTeam?.name }}</div>
    </div>
    <RouterLink :to="{ name: 'slots', params: { team } }" class="web-action">{{ t('schedule.slots') }}</RouterLink>
    <IonButton @click="addOn(month === today.slice(0, 7) ? today : `${month}-01`)">{{ t('webSchedule.addOneOff') }}</IonButton>
  </header>
  <div v-if="error" class="text-danger mb-2" role="alert">{{ error }}</div>

  <div class="web-schedule" :class="{ 'with-panel': panel }">
    <div>
      <div class="d-flex align-items-center gap-2 mb-2 web-button-row">
        <IonButton fill="outline" size="small" :aria-label="t('schedule.previousMonth')" @click="shift(-1)"><IonIcon slot="icon-only" :icon="chevronBack" /></IonButton>
        <IonButton fill="outline" size="small" :aria-label="t('schedule.nextMonth')" @click="shift(1)"><IonIcon slot="icon-only" :icon="chevronForward" /></IonButton>
        <IonButton fill="clear" size="small" @click="shift(0)">{{ t('schedule.today') }}</IonButton>
        <h2 class="web-month-title m-0">{{ title }}</h2>
      </div>
      <div class="web-month" :class="{ loading: items === null }">
        <div v-for="(w, i) in weekdays" :key="i" class="web-weekday">{{ w }}</div>
        <template v-for="(week, wi) in weeks" :key="wi">
          <div
            v-for="day in week"
            :key="day"
            class="web-day"
            :class="{ outside: !day.startsWith(month), today: day === today }"
            :title="t('webSchedule.addOn')"
            @click.self="addOn(day)"
          >
            <div class="web-day-number" @click="addOn(day)">{{ Number(day.slice(8)) }}</div>
            <button
              v-for="item in byDay.get(day) ?? []"
              :key="item.id"
              type="button"
              class="web-entry"
              :class="[`kind-${item.kind}`, { cancelled: item.cancelled, chosen: selected && sameTraining(item, selected) }]"
              :title="[times(item, day), name(item), item.location, item.cancelled ? t('schedule.cancelled') : ''].filter(Boolean).join(' · ')"
              @click="select(item)"
            >
              <span class="time">{{ times(item, day) }}</span><span class="name">{{ name(item) }}</span>
            </button>
          </div>
        </template>
      </div>
      <p class="web-muted small mt-2">{{ t('webSchedule.timesHint', { zone: ownZone }) }}</p>
    </div>

    <aside v-if="panel" class="web-panel" @keydown.esc="close">
      <div class="d-flex align-items-start gap-2">
        <h2 class="flex-grow-1 m-0">{{ panel === 'new' ? t('webSchedule.addOneOff') : selected ? name(selected) : '' }}</h2>
        <button type="button" class="web-link-button web-close" :aria-label="t('common.close')" @click="close">×</button>
      </div>

      <template v-if="panel === 'item' && selected">
        <div :class="{ 'text-decoration-line-through': selected.cancelled }">{{ longDate(selected.start) }} – {{ daysOf(selected).length > 1 ? longDate(selected.end) : clock(selected.end) }}</div>
        <div class="web-muted">{{ [t(`event.kind.${selected.kind}`), selected.location].filter(Boolean).join(' · ') }}</div>
        <div v-if="selected.time_zone !== ownZone" class="web-muted small">{{ t('webSchedule.zoneOf', { zone: selected.time_zone }) }}</div>
        <div v-if="selected.cancelled" class="text-danger">{{ t('schedule.cancelled') }}</div>
        <div v-if="!isOneOff(selected)" class="web-muted small">{{ t('webSchedule.fromSlot') }}</div>
        <div class="web-panel-actions">
          <IonButton :disabled="busy" @click="openPage(selected)">{{ t('webSchedule.openPage') }}</IonButton>
          <IonButton fill="outline" :disabled="busy" @click="startEdit(selected)">{{ isOneOff(selected) ? t('webMembers.edit') : t('schedule.move') }}</IonButton>
          <IonButton fill="outline" :disabled="busy" @click="toggleCancel(selected)">{{ selected.cancelled ? t('schedule.reinstate') : t('schedule.cancel') }}</IonButton>
          <IonButton v-if="isOneOff(selected)" fill="outline" color="danger" :disabled="busy" @click="remove(selected)">{{ t('common.delete') }}</IonButton>
        </div>
      </template>

      <form v-if="panel === 'edit' || panel === 'new'" class="web-form" @submit.prevent="panel === 'new' ? saveNew() : saveEdit()">
        <template v-if="panel === 'new' || (selected && isOneOff(selected))">
          <label class="web-field">
            {{ t('webSchedule.kind') }}
            <select v-model="draft.kind">
              <option v-for="k in KINDS" :key="k" :value="k">{{ t(`event.kind.${k}`) }}</option>
            </select>
          </label>
          <label class="web-field">{{ t('schedule.name') }}<input v-model="draft.name" type="text" maxlength="150" /></label>
        </template>
        <label class="web-field">{{ t('schedule.start') }}<input v-model="draft.start" type="datetime-local" required /></label>
        <label class="web-field">{{ t('schedule.end') }}<input v-model="draft.end" type="datetime-local" required /></label>
        <label class="web-field">{{ t('schedule.location') }}<input v-model="draft.location" type="text" maxlength="150" /></label>
        <div v-if="panelError" class="text-danger" role="alert">{{ panelError }}</div>
        <div class="d-flex gap-2 web-button-row">
          <IonButton type="submit" :disabled="busy">{{ t('common.save') }}</IonButton>
          <IonButton fill="outline" :disabled="busy" @click="panel === 'new' ? close() : (panel = 'item')">{{ t('common.cancel') }}</IonButton>
        </div>
      </form>
      <div v-if="panel === 'item' && panelError" class="text-danger" role="alert">{{ panelError }}</div>
    </aside>
  </div>
</template>

<style scoped>
.web-schedule {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}
.web-schedule.with-panel {
  grid-template-columns: minmax(0, 1fr) 320px;
}
.web-month-title {
  font-size: 1.15rem;
  margin-left: 8px !important;
}
.web-month {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  border-top: 1px solid var(--ion-color-step-150, rgba(127, 127, 127, 0.25));
  border-left: 1px solid var(--ion-color-step-150, rgba(127, 127, 127, 0.25));
}
.web-month.loading {
  opacity: 0.5;
}
.web-weekday {
  padding: 4px 6px;
  font-size: 0.8rem;
  color: var(--ion-color-medium);
  border-right: 1px solid var(--ion-color-step-150, rgba(127, 127, 127, 0.25));
  border-bottom: 1px solid var(--ion-color-step-150, rgba(127, 127, 127, 0.25));
}
.web-day {
  min-height: 112px;
  padding: 4px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  border-right: 1px solid var(--ion-color-step-150, rgba(127, 127, 127, 0.25));
  border-bottom: 1px solid var(--ion-color-step-150, rgba(127, 127, 127, 0.25));
  cursor: copy;
  min-width: 0;
}
.web-day:hover {
  background: rgba(var(--ion-color-primary-rgb), 0.04);
}
.web-day.outside {
  background: var(--ion-color-step-50, rgba(127, 127, 127, 0.06));
}
.web-day.outside .web-day-number {
  color: var(--ion-color-medium);
}
.web-day-number {
  font-size: 0.8rem;
  align-self: flex-start;
  padding: 0 4px;
  border-radius: 10px;
}
.web-day.today .web-day-number {
  background: var(--ion-color-primary);
  color: var(--ion-color-primary-contrast);
  font-weight: 600;
}
.web-entry {
  display: block;
  width: 100%;
  text-align: left;
  font: inherit;
  font-size: 0.8rem;
  line-height: 1.25;
  padding: 2px 4px;
  border: none;
  border-left: 3px solid var(--ion-color-primary);
  border-radius: 3px;
  background: rgba(var(--ion-color-primary-rgb), 0.1);
  color: inherit;
  cursor: pointer;
}
.web-entry .time,
.web-entry .name {
  display: block;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.web-entry .time {
  font-size: 0.75rem;
  font-variant-numeric: tabular-nums;
  color: var(--ion-color-medium);
}
.web-entry.kind-competition {
  border-left-color: var(--ion-color-warning);
  background: rgba(var(--ion-color-warning-rgb), 0.14);
}
.web-entry.kind-camp {
  border-left-color: var(--ion-color-success);
  background: rgba(var(--ion-color-success-rgb), 0.14);
}
.web-entry.cancelled {
  text-decoration: line-through;
  opacity: 0.6;
}
.web-entry.chosen {
  outline: 2px solid var(--ion-color-primary);
  outline-offset: -1px;
}
.web-panel {
  position: sticky;
  top: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px;
  border: 1px solid var(--ion-color-step-150, rgba(127, 127, 127, 0.25));
  border-radius: 8px;
}
.web-panel h2 {
  font-size: 1.1rem;
}
.web-panel .web-field input,
.web-panel .web-field select {
  width: 100%;
}
.web-panel-actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 8px;
}
.web-close {
  font-size: 1.4rem;
  line-height: 1;
  color: var(--ion-color-medium);
}
</style>
