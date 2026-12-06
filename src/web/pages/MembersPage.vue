<script setup lang="ts">
import { alertController, IonButton, IonInput, IonSelect, IonSelectOption } from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import CompetitionDetails from '@/components/CompetitionDetails.vue'
import TeamClubSetting from '@/components/TeamClubSetting.vue'
import type { components } from '@/lib/api-types'
import { classLine, seasonKey, type ArcherClass } from '@/lib/archer-class'
import { emptyForm, toBody, toForm, type Details } from '@/lib/archer-details'
import { findAssociation, NEEDS_WORDS } from '@/lib/associations'
import { clubApi, clubLabel } from '@/lib/clubs'
import { formatCode } from '@/lib/codes'
import { roleChangeWarning, sortMembers, TEAM_ROLES, type TeamRole } from '@/lib/team-admin'
import { drawLengthUnit } from '@/lib/units'

import AddArchers from '../AddArchers.vue'
import InvitesPanel from '../InvitesPanel.vue'
import { confirm } from '../confirm'
import { load } from '../load'
import { codeText, copy } from '../share-text'
import { unitsOf } from '../units'
import { useWebAuth } from '../useWebAuth'

type Member = components['schemas']['Member']
type Side = '' | 'right' | 'left'

// The members of a team (#205). Everyone here coaches the team; the rights are the app's and the server checks each:
// admins change roles, remove members and manage invites; every coach adds, edits and deletes archers without an
// account. A profile without an account is deleted, not removed (without its team nobody could see it any more).
const props = defineProps<{ team: number }>()
const { t, locale } = useI18n()
const { api, coachedTeams, me, reloadAccount } = useWebAuth()
const clubs = clubApi(api)

const thisTeam = computed(() => coachedTeams.value?.find((x) => x.id === props.team) ?? null)
const isAdmin = computed(() => thisTeam.value?.my_role === 'admin')
const members = ref<Member[] | null>(null)
const error = ref<string | null>(null)
// Bumped after a role change that did not happen, so the select shows the role again.
const version = ref(0)

async function loadMembers() {
  const result = await load(() => api.GET('/api/teams/{team_id}/members/', { params: { path: { team_id: props.team } } }))
  if ('error' in result) error.value = result.error
  else members.value = sortMembers(result.data)
}

const teamNames = computed(() => members.value?.map((m) => m.name).filter(Boolean) ?? [])
const label = (m: Member) => m.name || m.email
const isMe = (m: Member) => m.user_id === me.value?.id
const units = computed(() => unitsOf(me.value))

/** Run a write; on failure show the server's message. True when it went through. */
async function write(call: () => Promise<{ response: Response; error?: unknown }>, failed: string): Promise<boolean> {
  error.value = null
  const result = await load(async () => {
    const { response, error: failure } = await call()
    return response.ok ? { data: true } : { error: failure }
  })
  if ('error' in result) error.value = result.error || failed
  return !('error' in result)
}

async function changeRole(m: Member, role: TeamRole) {
  const warning = roleChangeWarning(m.role as TeamRole, role)
  if (!warning) return
  const asked = await confirm(t('webMembers.roleHeader'), `${t('teams.changeTo', { name: label(m), role: t(`roles.${role}`) })}. ${t(warning)}`, t('webMembers.changeRole'))
  const path = { team_id: props.team, user_id: m.user_id }
  if (asked && (await write(() => api.PATCH('/api/teams/{team_id}/members/{user_id}/', { params: { path }, body: { role } }), t('webMembers.notChanged')))) {
    if (isMe(m)) await reloadAccount() // stepping down changes what this page offers
  }
  version.value++
  await loadMembers()
}

async function remove(m: Member) {
  if (!(await confirm(t('webMembers.removeHeader'), t('webMembers.removeMessage', { name: label(m) }), t('teams.remove'), 'destructive'))) return
  const path = { team_id: props.team, user_id: m.user_id }
  if (await write(() => api.DELETE('/api/teams/{team_id}/members/{user_id}/', { params: { path } }), t('webMembers.notRemoved'))) await loadMembers()
}

async function deleteProfile(m: Member) {
  if (!(await confirm(t('archer.deleteProfile'), t('archer.deleteMessage', { name: label(m) }), t('common.delete'), 'destructive'))) return
  const path = { team_id: props.team, user_id: m.user_id }
  if (await write(() => api.DELETE('/api/teams/{team_id}/archers/{user_id}/', { params: { path } }), t('webMembers.notDeleted'))) await loadMembers()
}

async function showCode(m: Member) {
  error.value = null
  const result = await load(() => api.POST('/api/teams/{team_id}/archers/{user_id}/claim-code/', { params: { path: { team_id: props.team, user_id: m.user_id } } }))
  if ('error' in result) return void (error.value = result.error)
  const claim = result.data
  const alert = await alertController.create({
    header: t('webMembers.codeFor', { name: label(m) }),
    message: `${formatCode(claim.code)}. ${t('archer.codeInfo', { date: date(claim.expires_at) })}`,
    buttons: [
      { text: t('common.close'), role: 'cancel' },
      {
        text: t('archer.copyMessage'),
        handler: () => {
          void copy(codeText('claim', thisTeam.value?.name ?? '', claim.code, claim.expires_at, locale.value)).then((ok) => {
            if (!ok) error.value = t('archer.copyFailed')
          })
        },
      },
    ],
  })
  await alert.present()
}

// One profile without an account at a time is edited, in a row below its own.
const editing = ref<number | null>(null)
const draft = ref({ name: '', birth: '', hand: '' as Side, eye: '' as Side })
const draftDetails = ref(emptyForm())
const saving = ref(false)
function edit(m: Member) {
  editing.value = m.user_id
  draft.value = { name: m.name, birth: m.date_of_birth ?? '', hand: (m.dominant_hand ?? '') as Side, eye: (m.dominant_eye ?? '') as Side }
  draftDetails.value = m.details ? toForm(m.details as Details, units.value) : emptyForm()
}
async function save(m: Member) {
  if (!draft.value.name.trim()) return void (error.value = t('webMembers.nameNeeded'))
  const sent = toBody(draftDetails.value, units.value)
  if ('problem' in sent) return void (error.value = t(sent.problem))
  saving.value = true
  const body = { name: draft.value.name.trim(), date_of_birth: draft.value.birth || null, dominant_hand: draft.value.hand, dominant_eye: draft.value.eye, ...sent.body }
  const path = { team_id: props.team, user_id: m.user_id }
  const ok = await write(() => api.PATCH('/api/teams/{team_id}/archers/{user_id}/', { params: { path }, body }), t('webMembers.notSaved'))
  saving.value = false
  if (!ok) return
  editing.value = null
  await loadMembers()
}

const date = (iso: string) => new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })
const birthday = (day: string) => new Date(`${day}T12:00:00`).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })
function details(m: Member): string {
  if (!m.managed) return m.also_shoots ? t('teams.sharesTraining') : ''
  const parts = [
    m.dominant_hand ? t('archer.handIs', { side: t(`account.${m.dominant_hand}`) }) : '',
    m.dominant_eye ? t('archer.eyeIs', { side: t(`account.${m.dominant_eye}`) }) : '',
    m.date_of_birth ? t('webMembers.born', { date: birthday(m.date_of_birth) }) : '',
  ]
  return parts.filter(Boolean).join(' · ')
}
const SIDES: Side[] = ['', 'right', 'left']

// The details for competitions (#228, the club from #229): the first row with club, association and licence number ("+1" for
// more, all as a tooltip), the bow types.
function shortName(key: string): string {
  return key ? (NEEDS_WORDS.includes(key) ? t(`competition.assoc.${key}`) : (findAssociation(key)?.short ?? key)) : ''
}
function association(m: Member): { text: string; title: string } {
  const rows = m.details?.affiliations ?? []
  if (!rows.length) return { text: '', title: '' }
  const first = rows[0]
  const more = rows.length > 1 ? ` +${rows.length - 1}` : ''
  const title = rows
    .map((r) => [r.club ? clubLabel(r.club, locale.value) : '', (r.association && findAssociation(r.association)?.name) || shortName(r.association), r.licence_number].filter(Boolean).join(', '))
    .join('\n')
  return { text: [first.club?.name, shortName(first.association), first.licence_number].filter(Boolean).join(' · ') + more, title }
}
// The class for the season (#230); a star when a coach set it, who and for which season in the tooltip. Changed in the app.
const classOf = (m: Member) => (m.details?.archer_class ?? null) as ArcherClass | null
function classTitle(m: Member): string {
  const c = classOf(m)
  if (!c) return ''
  const season = t(seasonKey(c), { year: c.season })
  return c.overridden ? `${season}. ${c.set_by ? t('archerClass.setBy', { name: c.set_by }) : t('archerClass.set')}` : season
}
const bowTypes = (m: Member) => (m.details?.bow_types ?? []).map((b) => t(`equipment.bowType.${b}`)).join(', ')

// The team's club changed: the team list carries it, the rows of the archers may have it now.
async function clubChanged() {
  await reloadAccount()
  await loadMembers()
}

// Another team in the sidebar reuses this page.
watch(
  () => props.team,
  () => {
    members.value = null
    error.value = null
    editing.value = null
    void loadMembers()
  },
  { immediate: true },
)
</script>

<template>
  <header class="web-page-head">
    <h1>{{ t('teams.members') }}</h1>
    <div class="web-muted">{{ thisTeam?.name }}</div>
  </header>
  <div v-if="error" class="text-danger mb-2" role="alert">{{ error }}</div>
  <p v-if="!members && !error" class="web-muted">{{ t('common.loading') }}</p>
  <template v-if="members">
    <TeamClubSetting v-if="isAdmin" :team-id="team" :club="thisTeam?.club ?? null" :api="api" class="web-team-club mb-4" @changed="clubChanged" />
    <p v-else-if="thisTeam?.club" class="mb-3">{{ t('teamClub.title') }}: {{ clubLabel(thisTeam.club, locale) }}</p>
    <div class="web-scroll-x">
      <table :key="version" class="web-table web-members">
      <thead>
        <tr>
          <th>{{ t('account.name') }}</th>
          <th>{{ t('teams.role') }}</th>
          <th>{{ t('webMembers.accountColumn') }}</th>
          <th>{{ t('webMembers.detailsColumn') }}</th>
          <th>{{ t('competition.column') }}</th>
          <th>{{ t('webMembers.joinedColumn') }}</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <template v-for="m in members" :key="m.user_id">
          <tr>
            <td>{{ label(m) }}<span v-if="isMe(m)" class="web-muted"> ({{ t('teams.you') }})</span></td>
            <td class="web-role-cell">
              <IonSelect
                v-if="isAdmin && !m.managed"
                :value="m.role"
                interface="popover"
                :aria-label="t('webMembers.roleOf', { name: label(m) })"
                @ion-change="changeRole(m, $event.detail.value)"
              >
                <IonSelectOption v-for="r in TEAM_ROLES" :key="r" :value="r">{{ t(`roles.${r}`) }}</IonSelectOption>
              </IonSelect>
              <template v-else>{{ t(`roles.${m.role}`) }}</template>
            </td>
            <td :class="{ 'web-muted': m.managed }">{{ m.managed ? t('teams.noAccount') : m.email }}</td>
            <td class="small web-details">{{ details(m) }}</td>
            <td class="small web-competition-cell">
              <div v-if="association(m).text" :title="association(m).title">{{ association(m).text }}</div>
              <div v-if="bowTypes(m)" class="web-muted">{{ bowTypes(m) }}</div>
              <div v-if="classOf(m)" :title="classTitle(m)">{{ classLine(classOf(m)!) }}<span v-if="classOf(m)!.overridden"> *</span></div>
            </td>
            <td class="text-nowrap">{{ date(m.joined_at) }}</td>
            <td class="text-end text-nowrap">
              <template v-if="m.managed">
                <button type="button" class="web-action web-link-button" @click="edit(m)">{{ t('webMembers.edit') }}</button>
                <button type="button" class="web-action web-link-button" :title="t('archer.link')" @click="showCode(m)">{{ t('webMembers.code') }}</button>
                <button type="button" class="web-action web-link-button" :title="t('archer.deleteProfile')" @click="deleteProfile(m)">{{ t('common.delete') }}</button>
              </template>
              <button v-else-if="isAdmin && !isMe(m)" type="button" class="web-action web-link-button" @click="remove(m)">{{ t('teams.remove') }}</button>
            </td>
          </tr>
          <tr v-if="editing === m.user_id" class="web-edit-row">
            <td colspan="7">
              <form class="d-flex flex-wrap align-items-end gap-3" @submit.prevent="save(m)" @keydown.esc="editing = null">
                <IonInput v-model="draft.name" :label="t('account.name')" label-placement="stacked" fill="outline" :maxlength="150" class="web-edit-name" />
                <label class="d-flex flex-column small">
                  {{ t('account.birth') }}
                  <input v-model="draft.birth" type="date" class="web-date" />
                </label>
                <IonSelect v-model="draft.hand" :label="t('account.hand')" label-placement="stacked" fill="outline" interface="popover" class="web-side-select">
                  <IonSelectOption v-for="s in SIDES" :key="s" :value="s">{{ s ? t(`account.${s}`) : t('account.notSet') }}</IonSelectOption>
                </IonSelect>
                <IonSelect v-model="draft.eye" :label="t('account.eye')" label-placement="stacked" fill="outline" interface="popover" class="web-side-select">
                  <IonSelectOption v-for="s in SIDES" :key="s" :value="s">{{ s ? t(`account.${s}`) : t('account.notSet') }}</IonSelectOption>
                </IonSelect>
                <IonInput
                  v-model="draftDetails.drawLength"
                  :label="t('competition.drawLength', { unit: drawLengthUnit(units) })"
                  label-placement="stacked"
                  fill="outline"
                  inputmode="decimal"
                  class="web-draw-length"
                />
                <div class="d-flex gap-2">
                  <IonButton type="submit" :disabled="saving">{{ t('common.save') }}</IonButton>
                  <IonButton fill="outline" :disabled="saving" @click="editing = null">{{ t('common.cancel') }}</IonButton>
                </div>
              </form>
              <p class="web-muted small mt-2 mb-0">{{ t('archer.birthHint') }}</p>
              <CompetitionDetails v-model="draftDetails" class="web-competition mt-3" :hint="t('competition.hintCoach')" :clubs="clubs" />
              <IonButton class="mt-3" :disabled="saving" @click="save(m)">{{ t('common.save') }}</IonButton>
            </td>
          </tr>
        </template>
      </tbody>
      </table>
    </div>
    <AddArchers :team="team" :team-names="teamNames" @added="loadMembers" />
    <InvitesPanel v-if="isAdmin" :key="team" :team="team" :team-name="thisTeam?.name ?? ''" />
    <p v-else class="web-muted small mt-4">{{ t('webMembers.adminsOnly') }}</p>
  </template>
</template>

<style scoped>
.web-members {
  max-width: 1200px;
}
.web-team-club {
  max-width: 520px;
}
.web-role-cell {
  min-width: 120px;
}
.web-role-cell ion-select {
  min-height: 0;
}
.web-details {
  min-width: 170px;
}
.web-competition-cell {
  min-width: 150px;
}
.web-draw-length {
  width: 140px;
}
.web-competition {
  max-width: 520px;
}
.web-edit-name {
  width: 220px;
}
.web-edit-row ion-button {
  min-width: max-content;
}
.web-side-select {
  width: 170px;
}
.web-edit-row ion-button {
  flex-shrink: 0;
}
.web-date {
  margin-top: 4px;
  padding: 10px;
  border: 1px solid var(--ion-color-medium);
  border-radius: 4px;
  background: transparent;
  color: inherit;
}
</style>
