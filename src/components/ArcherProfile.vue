<script setup lang="ts">
import { alertController, IonButton, IonItem, IonLabel, IonList, IonListHeader, IonNote } from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import AppAvatar from '@/components/AppAvatar.vue'
import AppButton from '@/components/AppButton.vue'
import AchievementsSummary from '@/components/AchievementsSummary.vue'
import ArcherBadges from '@/components/ArcherBadges.vue'
import ArcherChecklists from '@/components/ArcherChecklists.vue'
import ArcherEquipmentSummary from '@/components/ArcherEquipmentSummary.vue'
import ArcherEvaluations from '@/components/ArcherEvaluations.vue'
import ArcherHomework from '@/components/ArcherHomework.vue'
import ArcherPhotos from '@/components/ArcherPhotos.vue'
import ArcherStatsSummary from '@/components/ArcherStatsSummary.vue'
import CompetitionSummary from '@/components/CompetitionSummary.vue'
import ErrorText from '@/components/ErrorText.vue'
import LatestGoals from '@/components/LatestGoals.vue'
import SectionLink from '@/components/SectionLink.vue'
import SessionCard from '@/components/SessionCard.vue'
import VersionBanner from '@/components/VersionBanner.vue'
import { reachable } from '@/composables/reachability'
import { useAuth } from '@/composables/useAuth'
import type { ProfileData } from '@/composables/useProfile'
import { useSessionSocial } from '@/composables/useSessionSocial'
import { errorMessage } from '@/lib/errors'
import { sectionLinks } from '@/lib/profile'

// The profile of a person, the same page for everyone (specs/design/one-profile.md): picture and name, where you stand, the
// equipment, the newest session as a card, evaluations, statistics, the latest photos and the latest coach note, each with a plus
// for a new one and an arrow to the rest. A section the viewer has no right to is left out: the data source only loads what the
// server allows. Yourself: data from the device first; anyone else: from the server. The screens put the menu in the app bar.
const props = defineProps<{ data: ProfileData; /** Where a coach's new training goes. */ newTraining?: string; archerMenuError?: string | null }>()
const { isLocal, api } = useAuth()
const coach = computed(() => props.data.coach)
const social = useSessionSocial()
const latest = computed(() => (props.data.latest ? social.apply([props.data.latest])[0]! : null))

// Friend requests from the profile, as on the Friends screen; the page loads the answer again afterwards.
const friendError = ref('')
async function friendAction(run: () => Promise<{ error?: unknown; response: Response }>): Promise<boolean> {
  friendError.value = ''
  let ok = false
  try {
    const { error, response } = await run()
    ok = response.ok
    if (!ok) friendError.value = errorMessage(error)
  } catch {
    friendError.value = errorMessage(undefined)
  }
  props.data.reloadArcher()
  return ok
}
const ask = () => props.data.id !== null && friendAction(() => api.POST('/api/friends/requests/', { body: { user: props.data.id! } }))
function answer(accept: boolean) {
  const request = props.data.friend?.request
  if (request == null) return
  const p = { params: { path: { request_id: request } } }
  void friendAction(() => (accept ? api.POST('/api/friends/requests/{request_id}/accept/', p) : api.DELETE('/api/friends/requests/{request_id}/', p)))
}

// Ending a friendship and blocking (specs/design/blocking.md), each after a question. A block outside a shared team hides the
// person, so the page goes back; inside a team it stays and offers to lift the block.
const { t } = useI18n()
const router = useRouter()
async function confirm(header: string, message: string, button: string, then: () => void) {
  const alert = await alertController.create({
    header,
    message,
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      { text: button, role: 'destructive', handler: then },
    ],
  })
  await alert.present()
}
const unfriend = () =>
  confirm(t('block.removeHeader'), t('block.removeMessage', { name: props.data.name }), t('block.remove'), () => answer(false))
const inTeam = () => props.data.relation === 'team' || props.data.relation === 'coaches'
function block() {
  const id = props.data.id
  if (id === null) return
  confirm(t('block.blockHeader'), t('block.blockMessage', { name: props.data.name }), t('block.block'), async () => {
    const path = { params: { path: { user_id: id } } }
    const stays = inTeam()
    if ((await friendAction(() => api.PUT('/api/people/{user_id}/block/', path))) && !stays) router.back()
  })
}
function unblock() {
  const id = props.data.id
  if (id !== null) void friendAction(() => api.DELETE('/api/people/{user_id}/block/', { params: { path: { user_id: id } } }))
}

const own = computed(() => props.data.own)
const id = computed(() => props.data.id)
const q = computed(() => `name=${encodeURIComponent(props.data.name)}`)
const links = computed(() =>
  sectionLinks({
    own: own.value,
    isLocal: isLocal.value,
    canEvaluate: props.data.canEvaluate,
    canNote: props.data.canNote,
    counts: {
      sessions: props.data.sessions.length,
      evaluations: props.data.evaluations?.length ?? 0,
      tiles: props.data.tiles.length,
      notes: props.data.latestNote ? 1 : 0,
      gear: !!props.data.bow || !!props.data.arrows,
      arrows: props.data.volume?.total ?? 0,
    },
  }),
)
// Yourself: the screens of the tabs and the lists of your own; a coach: the screens of the archer.
const where = computed(() => {
  const a = id.value
  return own.value
    ? {
        gear: '/equipment',
        sessions: '/training',
        evaluations: a === null ? undefined : `/archers/${a}/evaluations`,
        evaluationsAdd: a === null ? undefined : `/evaluate?archer=${a}&kind=self`,
        stats: '/stats',
        photos: '/media',
        photosAdd: '/media?add=1',
        notes: a === null ? undefined : `/archers/${a}/notes`,
      }
    : {
        gear: `/archers/${a}/equipment?${q.value}`,
        sessions: `/archers/${a}/sessions?${q.value}`,
        evaluations: `/archers/${a}/evaluations?${q.value}`,
        evaluationsAdd: `/evaluate?archer=${a}&kind=coach&${q.value}`,
        stats: `/archers/${a}/stats?${q.value}`,
        photos: `/media?owner=${a}&${q.value}`,
        photosAdd: `/media?owner=${a}&${q.value}&add=1`,
        notes: `/archers/${a}/notes?${q.value}`,
      }
})

// The picture as the page's cover; when the link has run out it is left out and the initials show.
const coverBroken = ref(false)
watch(
  () => props.data.avatarUrl,
  () => (coverBroken.value = false),
)
const noCover = computed(() => !props.data.avatarUrl || coverBroken.value)
const showNotes = computed(() => (own.value ? id.value !== null : coach.value))
</script>

<template>
  <div class="screen">
    <VersionBanner v-if="own" />
    <div v-if="own && id === null" class="muted">{{ $t('local.homeTitle') }}</div>
    <img v-if="data.avatarUrl && !coverBroken" :src="data.avatarUrl" :alt="$t('avatar.alt', { name: data.name })" class="cover" @error="coverBroken = true" />
    <div v-if="noCover || data.profileLine" class="d-flex align-items-center gap-3">
      <AppAvatar v-if="noCover" :name="data.name" :size="72" />
      <div v-if="data.profileLine" class="muted min-w-0">{{ data.profileLine }}</div>
    </div>
    <template v-if="!own && data.friend">
      <div v-if="data.relation" class="muted">{{ $t(`person.relation.${data.relation}`) }}</div>
      <div class="d-flex flex-wrap gap-2 friend-buttons">
        <IonButton v-if="data.friend.state === 'none' && data.friend.canAsk" size="small" @click="ask">{{ $t('friends.ask') }}</IonButton>
        <template v-else-if="data.friend.state === 'received'">
          <IonButton size="small" @click="answer(true)">{{ $t('friends.accept') }}</IonButton>
          <IonButton size="small" fill="outline" @click="answer(false)">{{ $t('friends.decline') }}</IonButton>
        </template>
        <IonButton v-else-if="data.friend.state === 'sent'" size="small" fill="outline" @click="answer(false)">{{ $t('friends.takeBack') }}</IonButton>
        <IonButton v-else-if="data.friend.state === 'friend'" size="small" fill="outline" @click="unfriend">{{ $t('block.remove') }}</IonButton>
        <IonButton v-if="data.friend.blocked" size="small" fill="outline" @click="unblock">{{ $t('block.lift') }}</IonButton>
        <IonButton v-else-if="data.friend.canBlock" size="small" fill="clear" color="danger" @click="block">{{ $t('block.block') }}</IonButton>
      </div>
      <div v-if="data.friend.blocked" class="muted">{{ $t('block.blockedInTeam') }}</div>
      <ErrorText :message="friendError" />
    </template>
    <div v-if="data.missing" class="muted">{{ $t('person.notFound') }}</div>
    <div v-if="data.managed" class="muted">{{ $t('archer.hasNoAccount', { name: data.name }) }}</div>
    <div v-if="data.consent" class="muted">{{ data.consent }}</div>
    <ErrorText :message="archerMenuError ?? null" />

    <ArcherBadges v-if="id !== null" :archer="id" :badges="data.badges" :can-award="!own && data.canNote" @changed="data.reloadArcher()" />
    <AchievementsSummary v-if="id !== null" :groups="data.achievements" :progress="data.achievementProgress" :own="own" :to="`/archers/${id}/achievements`" />

    <CompetitionSummary :details="data.details" :own="own" :to="data.detailsTo" :clubs="data.clubs" :archer="data.id" :class-team="data.classTeam" @class-changed="data.reloadArcher()" />

    <ArcherEquipmentSummary
      v-if="own || data.equipmentShown"
      :bow="data.bow"
      :arrows="data.arrows"
      :loaded="data.gearLoaded"
      :error="data.gearError"
      :to="links.gearArrow ? where.gear : undefined"
      :add="links.gearPlus ? where.gear : undefined"
    />

    <div class="d-flex flex-column gap-2">
      <div class="d-flex align-items-center justify-content-between">
        <h2 class="h5 m-0">{{ $t('archer.latestTraining') }}</h2>
        <SectionLink
          :add="own ? '/training/new' : coach ? newTraining : undefined"
          :add-label="own ? $t('training.start') : data.managed ? $t('archer.startFor', { name: data.name }) : $t('archer.openSession')"
          :to="data.sessionsTo"
        />
      </div>
      <ErrorText :message="data.sessionsError" />
      <div v-if="data.sessionsLoading">{{ $t('common.loading') }}</div>
      <div v-else-if="!latest" class="d-flex flex-column gap-2">
        <div>{{ own ? $t('home.noSessions') : coach ? $t('archer.noSessions') : $t('person.noSessions') }}</div>
        <AppButton v-if="own" router-link="/training/new">{{ $t('training.start') }}</AppButton>
      </div>
      <template v-else>
        <div v-if="data.readOnly" class="muted">{{ $t('person.readOnly') }}</div>
        <SessionCard :row="latest" :name="data.name" :avatar-url="data.avatarUrl" :offline="!reachable" :read-only="data.readOnly" @thumb="social.thumb" />
      </template>
    </div>

    <template v-if="own ? id !== null : coach">
      <ArcherEvaluations
        :evaluations="data.evaluations"
        :error="data.evaluationsError"
        :quiet="own"
        :to="links.evaluationsArrow ? where.evaluations : undefined"
        :add="links.evaluationsPlus ? where.evaluationsAdd : undefined"
        :add-label="own ? $t('evaluations.newSelf') : $t('evaluations.new')"
      />
      <LatestGoals v-if="own && id !== null" :user-id="id" :evaluations="data.evaluations" />
    </template>

    <ArcherHomework v-if="id !== null && (own || coach)" :archer="id" :archer-name="data.name" :can-give="!own && data.canNote" />

    <ArcherChecklists v-if="id !== null && (own || coach)" :archer="id" :archer-name="data.name" :can-assign="!own && data.canNote" />

    <ArcherStatsSummary v-if="coach" :volume="data.volume" :error="data.statsError" :to="links.statsArrow ? where.stats : undefined" />
    <ArcherPhotos v-if="coach || data.tiles.length" :tiles="data.tiles" :loaded="data.tilesLoaded" :error="data.tilesError" :to="coach && links.photosArrow ? where.photos : undefined" :add="coach ? where.photosAdd : undefined" />

    <div v-if="showNotes" class="d-flex flex-column gap-2">
      <div class="d-flex align-items-center justify-content-between">
        <h2 class="h5 m-0">{{ own ? $t('notes.fromCoaches') : $t('notes.coachNotes') }}</h2>
        <SectionLink :add="links.notesPlus ? where.notes : undefined" :add-label="$t('notes.newNote')" :to="links.notesArrow ? where.notes : undefined" />
      </div>
      <div v-if="data.latestNote" class="note">
        <div class="muted">{{ data.latestNote.author_name && own ? `${data.latestNote.author_name} · ` : '' }}{{ new Date(data.latestNote.created_at).toLocaleDateString() }}</div>
        <div class="clamp">{{ data.latestNote.body || $t('notes.drawingOnly') }}</div>
      </div>
      <div v-else-if="data.notesLoaded">{{ $t('archer.noNotes') }}</div>
    </div>

    <template v-if="own && id !== null">
      <div v-if="data.teamsLoaded && data.teams.length === 0">{{ $t('home.noTeam') }}</div>
      <IonList v-if="data.teams.length > 0" inset>
        <IonListHeader>{{ $t('home.yourTeams') }}</IonListHeader>
        <IonItem v-for="team in data.teams" :key="team.id" :router-link="`/team/${team.id}`" detail lines="full">
          <IonLabel>{{ team.name }}</IonLabel>
          <IonNote slot="end">{{ $t(`roles.${team.my_role}`) }}</IonNote>
        </IonItem>
      </IonList>
    </template>
  </div>
</template>

<style scoped>
.cover {
  display: block;
  width: 100%;
  height: 240px;
  object-fit: cover;
  object-position: center 25%;
  border-radius: 12px;
}
.min-w-0 {
  min-width: 0;
}
.friend-buttons > ion-button {
  flex: none; /* main.css stretches buttons in a row */
}
.clamp {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  white-space: pre-line;
}
</style>
