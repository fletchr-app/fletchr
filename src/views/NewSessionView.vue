<script setup lang="ts">
import { IonDatetime, IonDatetimeButton, IonModal, IonSelect, IonSelectOption, IonToggle, onIonViewWillEnter } from '@ionic/vue'
import AppPage from '@/components/AppPage.vue'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import ChipGroup from '@/components/ChipGroup.vue'
import EventChips from '@/components/EventChips.vue'
import ErrorText from '@/components/ErrorText.vue'
import FormField from '@/components/FormField.vue'
import GearPicker from '@/components/GearPicker.vue'
import { useAgenda } from '@/composables/useAgenda'
import { useScheduleCache } from '@/composables/useScheduleCache'
import { useEquipment } from '@/composables/useEquipment'
import { useLog } from '@/composables/useLog'
import { useNumberArrows } from '@/composables/useNumberArrows'
import { useUnits } from '@/composables/useUnits'
import { FACES } from '@/lib/faces'
import { defaultChoice, type Environment, firstEndDefaults, gearFor, type LogSession, type SessionType, sessionTypeKey, usesEnds } from '@/lib/log-model'
import { type EventLink, linkOf, preselected } from '@/lib/schedule'
import { DEFAULT_DURATION_MIN, DURATIONS_MIN, isPast, MAX_BACKDATE_DAYS, sessionTimes, startRange, toLocalValue } from '@/lib/session-time'

const { t, locale } = useI18n()
const TYPES = computed<{ value: SessionType; label: string }[]>(() =>
  (['scoring', 'competition', 'volume', 'technique'] as const).map((value) => ({ value, label: t(sessionTypeKey(value)) })),
)
const ENVIRONMENTS = computed<{ value: Environment; label: string }[]>(() => [
  { value: 'indoor', label: t('newSession.indoor') },
  { value: 'outdoor', label: t('newSession.outdoor') },
  { value: '', label: t('newSession.notSet') },
])

const route = useRoute()
const router = useRouter()
// A coach logging for an archer without an account (?for=<id>&name=...): no equipment, it is the archer's.
const archer = route.query.for ? { id: Number(route.query.for), name: String(route.query.name ?? t('newSession.theArcher')) } : undefined
// A coach opening a session for the archer (?open=1): no type, no ends, no equipment; photos, videos and notes go into it.
// For an archer with an account (managed=0) the results stay the archer's.
const open = route.query.open === '1'
const managed = route.query.managed === '1'
const { startSession, sessions, equipment } = useLog()
const { refresh: refreshEquipment } = useEquipment()
const { numbering, setNumbering } = useNumberArrows()
const { distanceField, distanceUnit, parseDistance } = useUnits()
const type = ref<SessionType>('scoring')
const environment = ref<Environment>('indoor')
const location = ref('')
// Until you choose, the equipment you used last is selected.
const picked = ref<{ bowKey: string | null; arrowSetKey: string | null } | null>(null)
const choice = computed(() => picked.value ?? defaultChoice(equipment.value, sessions.value))

// Pick up equipment added since the last time: only works with a connection, otherwise the copy on the device is used.
onMounted(() => void refreshEquipment())

// The training of your team that takes place then, offered with "None". When exactly one overlaps it is preselected;
// nothing is linked unless you confirm or choose. Without a connection the copy of the schedule on the phone is used.
const { suggest, load: loadAgenda } = useAgenda()
const { writableTeams } = useScheduleCache()
// For an archer without an account or one you open a session for: only the teams you may write notes about them in.
const archerTeams = ref<number[] | null>(null)
onMounted(() => {
  void loadAgenda()
  if (archer) void writableTeams(archer.id).then((teams) => (archerTeams.value = teams?.map((team) => team.id) ?? null))
})
const eventPicked = ref<EventLink | null | undefined>(undefined)
const eventTouched = ref(false)
const suggestions = computed(() => {
  if (archer && archerTeams.value === null) return []
  const times = sessionTimes(startLocal.value, Number(duration.value), new Date())
  if ('error' in times) return []
  return suggest(times.started_at, times.ended_at, { preferKind: type.value === 'competition' ? 'competition' : undefined, teams: archerTeams.value ?? undefined })
})
const event = computed<EventLink | null | undefined>({
  get: () => (eventTouched.value ? eventPicked.value : (() => { const one = preselected(suggestions.value); return one ? linkOf(one) : undefined })()),
  set: (link) => {
    eventTouched.value = true
    eventPicked.value = link
  },
})

// Settings of the first end. Until you change one, it follows indoor/outdoor.
const typed = ref<{ distance?: string; face?: string; arrows?: string }>({})
const defaults = computed(() => firstEndDefaults(environment.value))
const distance = computed({ get: () => typed.value.distance ?? distanceField(defaults.value.distance_m), set: (v) => (typed.value.distance = v) })
const faceSlug = computed({ get: () => typed.value.face ?? defaults.value.face, set: (v) => (typed.value.face = v) })
const arrows = computed({ get: () => typed.value.arrows ?? String(defaults.value.arrows_per_end), set: (v) => (typed.value.arrows = v) })
const error = ref<string | null>(null)

// When the training took place. Until you change it, it is now. A start in the past makes a finished session.
const startLocal = ref(toLocalValue(new Date()))
const duration = ref(String(DEFAULT_DURATION_MIN))
const range = ref(startRange(new Date()))
// Ionic keeps this screen alive after a session was started (the route is replaced), so setup does not run again:
// without this the next new session would start at the time of the first one.
onIonViewWillEnter(() => {
  const now = new Date()
  startLocal.value = toLocalValue(now)
  duration.value = String(DEFAULT_DURATION_MIN)
  range.value = startRange(now)
})
const DURATIONS = DURATIONS_MIN.map((value) => ({ value: String(value), label: value % 60 === 0 ? `${value / 60} h` : `${(value / 60).toString().replace('.', locale.value === 'de' ? ',' : '.')} h` }))
const past = computed(() => isPast(new Date(startLocal.value), new Date()))

function start() {
  const times = sessionTimes(startLocal.value, Number(duration.value), new Date())
  if ('error' in times) return (error.value = t(times.error, { days: MAX_BACKDATE_DAYS }))
  // A finished session stays when nothing is entered yet (photos or notes can follow), and has no live state.
  const when: Partial<LogSession> = { ...times, ...(times.ended_at ? { keep: true } : {}), ...(event.value !== undefined ? { event: event.value } : {}) }
  if (open && archer) {
    const id = startSession('', environment.value, location.value.trim(), undefined, archer, { keep: true, noResults: !managed, ...when })
    return void router.replace(`/training/${id}`)
  }
  const metres = parseDistance(distance.value)
  const ends = usesEnds(type.value)
  if (ends && metres === null) return (error.value = t('newSession.enterDistance'))
  if (ends && !(Number(arrows.value) >= 1 && Number(arrows.value) <= 12)) return (error.value = t('newSession.arrowsRange'))
  const { bowKey, arrowSetKey } = choice.value
  const gear = archer || bowKey === null ? undefined : gearFor(equipment.value, bowKey, arrowSetKey)
  const overview = `/training/${startSession(type.value, environment.value, location.value.trim(), gear, archer, when)}`
  // Straight to the first end, with the overview behind it. The push waits for the replace: started at once, it would
  // cancel it, and the back button would lead to this screen instead of the overview.
  const replaced = router.replace(overview)
  if (ends) void replaced.then(() => router.push({ path: `${overview}/end`, query: { distance: String(metres), face: faceSlug.value, arrows: String(Math.round(Number(arrows.value))) } }))
}
</script>

<template>
  <AppPage :title="open && archer ? $t('newSession.openTitle', { name: archer.name }) : archer ? $t('newSession.forTitle', { name: archer.name }) : $t('newSession.title')">
    <div class="screen">
      <ChipGroup v-if="!open" v-model="type" :label="$t('newSession.type')" :options="TYPES" />
      <ChipGroup v-model="environment" :label="$t('newSession.where')" :options="ENVIRONMENTS" />
      <FormField v-model="location" :label="$t('newSession.location')" capitalize="sentences" />
      <div class="d-flex align-items-center justify-content-between gap-2">
        <span>{{ $t('newSession.startedAt') }}</span>
        <IonDatetimeButton datetime="session-start" />
      </div>
      <IonModal :keep-contents-mounted="true">
        <IonDatetime id="session-start" v-model="startLocal" :min="range.min" :max="range.max" :locale="locale" :first-day-of-week="1" />
      </IonModal>
      <ChipGroup v-if="past" v-model="duration" :label="$t('newSession.duration')" :options="DURATIONS" />
      <EventChips v-if="suggestions.length > 0" v-model="event" :suggestions="suggestions" />
      <template v-if="!open && usesEnds(type)">
        <div class="row g-3">
          <div class="col-6"><FormField v-model="distance" :label="$t('newSession.distance', { unit: distanceUnit() })" inputmode="decimal" /></div>
          <div class="col-6"><FormField v-model="arrows" :label="$t('newSession.arrowsPerEnd')" inputmode="numeric" /></div>
        </div>
        <IonSelect v-model="faceSlug" :label="$t('newSession.face')" label-placement="stacked" fill="outline" interface="action-sheet" :cancel-text="$t('common.cancel')">
          <IonSelectOption v-for="f in FACES" :key="f.slug" :value="f.slug">{{ f.name }}</IonSelectOption>
        </IonSelect>
        <IonToggle :checked="numbering" class="ion-text-wrap" @ion-change="setNumbering($event.detail.checked)">{{ $t('newSession.numberArrows') }}</IonToggle>
      </template>
      <GearPicker v-if="!archer && !open" :equipment="equipment" :bow-key="choice.bowKey" :arrow-set-key="choice.arrowSetKey" @change="(b, a) => (picked = { bowKey: b, arrowSetKey: a })" />
    </div>
    <!-- The error sits above the button, so it is seen without scrolling. -->
    <template #footer>
      <ErrorText :message="error" class="mb-2" />
      <AppButton @click="start">{{ open ? $t('newSession.openStart') : past ? $t('newSession.save') : $t('newSession.start') }}</AppButton>
    </template>
  </AppPage>
</template>
