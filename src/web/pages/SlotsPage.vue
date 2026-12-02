<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import type { components } from '@/lib/api-types'
import { addDays } from '@/lib/calendar'
import { dayKey } from '@/lib/schedule'

import { confirm } from '../confirm'
import { load } from '../load'
import { scheduleApi } from '../schedule-api'
import { useWebAuth } from '../useWebAuth'

type Slot = components['schemas']['Slot']

// The weekly trainings of a team (#204), as the app's slot editor with a table. Their trainings are in the month view. The times
// of a slot whose later trainings are in use cannot change in place: "change from" ends the slot and starts a new one that day.
const props = defineProps<{ team: number }>()
const { t, locale } = useI18n()
const { api, coachedTeams } = useWebAuth()
const { putSlot, deleteSlot } = scheduleApi()

const thisTeam = computed(() => coachedTeams.value?.find((x) => x.id === props.team) ?? null)
const slots = ref<Slot[] | null>(null)
const error = ref<string | null>(null)

async function loadSlots() {
  const result = await load(() => api.GET('/api/slots/', { params: { query: { team: props.team } } }))
  if ('error' in result) error.value = result.error
  else slots.value = [...result.data].sort((a, b) => a.weekday - b.weekday || a.start_time.localeCompare(b.start_time) || a.valid_from.localeCompare(b.valid_from))
}

// The server counts Monday as 0.
const weekdayName = (i: number) => new Date(2024, 0, 1 + i).toLocaleDateString(locale.value, { weekday: 'long' })
const clock = (time: string) => time.slice(0, 5)
const date = (day: string) => new Date(`${day}T12:00:00`).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })
const today = () => dayKey(new Date().toISOString())
const ended = (s: Slot) => !!s.valid_until && s.valid_until < today()
const ownZone = Intl.DateTimeFormat().resolvedOptions().timeZone
function pause(s: Slot): string {
  if (!s.pause_from) return ''
  return s.pause_until ? `${date(s.pause_from)} – ${date(s.pause_until)}` : t('webSchedule.pauseOpen', { date: date(s.pause_from) })
}

// One slot at a time is edited, in the form under the table; `null` with the form open is a new one.
const open = ref(false)
const editing = ref<Slot | null>(null)
const draft = ref(blank())
const askChangeFrom = ref(false)
const changeFrom = ref('')
const saving = ref(false)

function blank() {
  return { weekday: 1, start: '18:00', end: '19:30', zone: ownZone, name: '', location: '', from: today(), until: '', pauseFrom: '', pauseUntil: '' }
}
function edit(slot: Slot | null) {
  editing.value = slot
  error.value = null
  askChangeFrom.value = false
  changeFrom.value = today()
  draft.value = slot
    ? {
        weekday: slot.weekday, start: clock(slot.start_time), end: clock(slot.end_time), zone: slot.time_zone, name: slot.name ?? '', location: slot.location ?? '',
        from: slot.valid_from, until: slot.valid_until ?? '', pauseFrom: slot.pause_from ?? '', pauseUntil: slot.pause_until ?? '',
      }
    : blank()
  open.value = true
}
const values = () => {
  const d = draft.value
  return {
    weekday: d.weekday, start_time: d.start, end_time: d.end, time_zone: d.zone.trim(), name: d.name.trim(), location: d.location.trim(),
    valid_from: d.from, valid_until: d.until || null, pause_from: d.pauseFrom || null, pause_until: d.pauseUntil || null,
  }
}
async function done() {
  open.value = false
  editing.value = null
  await loadSlots()
}

async function save() {
  error.value = null
  saving.value = true
  const result = await putSlot(props.team, editing.value?.id ?? null, values())
  saving.value = false
  if (result.ok) return done()
  if (result.status === 409) askChangeFrom.value = true
  error.value = result.message
}

/** Start a new slot with the new values on `changeFrom`, then end the old one the day before. */
async function saveFromDay() {
  const old = editing.value
  if (!old || !changeFrom.value) return
  error.value = null
  saving.value = true
  const created = await putSlot(props.team, null, { ...values(), valid_from: changeFrom.value, valid_until: old.valid_until ?? null })
  const result = created.ok ? await putSlot(props.team, old.id, { valid_until: addDays(changeFrom.value, -1) }) : created
  saving.value = false
  if (result.ok) return done()
  error.value = result.message
  if (created.ok) await loadSlots() // the new slot exists; the old one still runs
}

async function remove(slot: Slot) {
  const what = `${weekdayName(slot.weekday)} ${clock(slot.start_time)}`
  if (!(await confirm(t('webSchedule.deleteSlot'), t('webSchedule.deleteSlotMessage', { slot: what }), t('common.delete'), 'destructive'))) return
  error.value = null
  const result = await deleteSlot(slot.id)
  if (!result.ok) return void (error.value = result.message)
  if (editing.value?.id === slot.id) open.value = false
  await loadSlots()
}

watch(
  () => props.team,
  () => {
    slots.value = null
    error.value = null
    open.value = false
    void loadSlots()
  },
  { immediate: true },
)
</script>

<template>
  <RouterLink :to="{ name: 'schedule', params: { team } }" class="web-back">← {{ t('schedule.agenda') }}</RouterLink>
  <header class="web-page-head">
    <h1>{{ t('schedule.slots') }}</h1>
    <div class="web-muted">{{ thisTeam?.name }}</div>
  </header>
  <div v-if="error && !open" class="text-danger mb-2" role="alert">{{ error }}</div>
  <p v-if="!slots && !error" class="web-muted">{{ t('common.loading') }}</p>
  <template v-if="slots">
    <p v-if="slots.length === 0" class="web-muted">{{ t('schedule.noSlots') }}</p>
    <div v-else class="web-scroll-x">
    <table class="web-table web-slots">
      <thead>
        <tr>
          <th>{{ t('schedule.weekday') }}</th>
          <th>{{ t('webSchedule.time') }}</th>
          <th>{{ t('webSchedule.nameColumn') }}</th>
          <th>{{ t('webSchedule.locationColumn') }}</th>
          <th>{{ t('webSchedule.validColumn') }}</th>
          <th>{{ t('webSchedule.pauseColumn') }}</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="s in slots" :key="s.id" :class="{ 'web-muted': ended(s), 'web-chosen-row': editing?.id === s.id && open }">
          <td>{{ weekdayName(s.weekday) }}</td>
          <td class="text-nowrap">
            {{ clock(s.start_time) }}–{{ clock(s.end_time) }}
            <div v-if="s.time_zone !== ownZone" class="small web-muted">{{ s.time_zone }}</div>
          </td>
          <td>{{ s.name }}</td>
          <td>{{ s.location }}</td>
          <td class="text-nowrap">{{ s.valid_until ? `${date(s.valid_from)} – ${date(s.valid_until)}` : t('webSchedule.since', { date: date(s.valid_from) }) }}</td>
          <td class="small">{{ pause(s) }}</td>
          <td class="text-end text-nowrap">
            <button type="button" class="web-action web-link-button" @click="edit(s)">{{ t('webMembers.edit') }}</button>
            <button type="button" class="web-action web-link-button" @click="remove(s)">{{ t('common.delete') }}</button>
          </td>
        </tr>
      </tbody>
    </table>
    </div>
    <div v-if="!open" class="web-button-row d-flex mt-3">
      <IonButton @click="edit(null)">{{ t('schedule.addSlot') }}</IonButton>
    </div>

    <section v-if="open" class="web-section">
      <h2>{{ editing ? t('webSchedule.editSlot') : t('schedule.addSlot') }}</h2>
      <form class="web-form" @submit.prevent="askChangeFrom ? saveFromDay() : save()" @keydown.esc="open = false">
        <div class="web-form-row">
          <label class="web-field">
            {{ t('schedule.weekday') }}
            <select v-model.number="draft.weekday">
              <option v-for="i in 7" :key="i" :value="i - 1">{{ weekdayName(i - 1) }}</option>
            </select>
          </label>
          <label class="web-field">{{ t('schedule.start') }}<input v-model="draft.start" type="time" required /></label>
          <label class="web-field">{{ t('schedule.end') }}<input v-model="draft.end" type="time" required /></label>
          <label class="web-field">{{ t('schedule.timeZone') }}<input v-model="draft.zone" type="text" required maxlength="64" class="web-field-zone" /></label>
        </div>
        <div class="web-form-row">
          <label class="web-field web-field-wide">{{ t('schedule.name') }}<input v-model="draft.name" type="text" maxlength="100" /></label>
          <label class="web-field web-field-wide">{{ t('schedule.location') }}<input v-model="draft.location" type="text" maxlength="150" /></label>
        </div>
        <div class="web-form-row">
          <label class="web-field">{{ t('schedule.from') }}<input v-model="draft.from" type="date" required /></label>
          <label class="web-field">{{ t('schedule.until') }}<input v-model="draft.until" type="date" /></label>
          <label class="web-field">{{ t('schedule.pauseFrom') }}<input v-model="draft.pauseFrom" type="date" /></label>
          <label class="web-field">{{ t('schedule.pauseUntil') }}<input v-model="draft.pauseUntil" type="date" /></label>
        </div>
        <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
        <div v-if="askChangeFrom" class="web-form-row">
          <label class="web-field">{{ t('schedule.changeFromDay') }}<input v-model="changeFrom" type="date" required /></label>
        </div>
        <div class="web-button-row d-flex gap-2">
          <IonButton type="submit" :disabled="saving">{{ askChangeFrom ? t('schedule.changeFrom') : t('common.save') }}</IonButton>
          <IonButton fill="outline" :disabled="saving" @click="open = false">{{ t('common.cancel') }}</IonButton>
        </div>
      </form>
    </section>
  </template>
</template>

<style scoped>
.web-slots {
  max-width: 1100px;
}
.web-chosen-row td {
  background: rgba(var(--ion-color-primary-rgb), 0.08);
}
</style>
