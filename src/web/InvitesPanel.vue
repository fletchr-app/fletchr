<script setup lang="ts">
import { IonButton, IonSelect, IonSelectOption } from '@ionic/vue'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { components } from '@/lib/api-types'
import { formatCode } from '@/lib/codes'
import { TEAM_ROLES, type TeamRole } from '@/lib/team-admin'

import { confirm } from './confirm'
import { load } from './load'
import { codeText, copy } from './share-text'
import { useWebAuth } from './useWebAuth'

type Invite = components['schemas']['Invite']

// The team's open invites, for admins (the server refuses everyone else): a new code for a role, the text to paste into
// a message, cancelling one.
const props = defineProps<{ team: number; teamName: string }>()
const emit = defineEmits<{ changed: [] }>()
const { t, locale } = useI18n()
const { api } = useWebAuth()

const invites = ref<Invite[] | null>(null)
const role = ref<TeamRole>('archer')
const error = ref<string | null>(null)
const note = ref<{ id: number; text: string } | null>(null)
const busy = ref(false)

async function loadInvites() {
  const result = await load(() => api.GET('/api/teams/{team_id}/invites/', { params: { path: { team_id: props.team } } }))
  if ('error' in result) error.value = result.error
  else invites.value = result.data
}
void loadInvites()

async function create() {
  busy.value = true
  error.value = null
  const result = await load(() => api.POST('/api/teams/{team_id}/invites/', { params: { path: { team_id: props.team } }, body: { role: role.value } }))
  busy.value = false
  if ('error' in result) return void (error.value = result.error)
  await loadInvites()
  emit('changed')
}

async function copyText(invite: Invite) {
  const ok = await copy(codeText('invite', props.teamName, invite.code, invite.expires_at, locale.value))
  note.value = { id: invite.id, text: ok ? t('teams.copied') : t('teams.copyFailed') }
}

async function cancel(invite: Invite) {
  if (!(await confirm(t('teams.cancelInvite'), t('webMembers.cancelInviteMessage', { code: formatCode(invite.code) }), t('teams.cancelInvite'), 'destructive'))) return
  error.value = null
  const { response } = await api.DELETE('/api/teams/{team_id}/invites/{id}/', { params: { path: { team_id: props.team, id: invite.id } } }).catch(() => ({ response: null }))
  if (!response?.ok) return void (error.value = response ? t('teams.cancelFailed') : t('common.serverNotReachable'))
  await loadInvites()
}

const date = (iso: string) => new Date(iso).toLocaleDateString(locale.value, { day: 'numeric', month: 'short', year: 'numeric' })
</script>

<template>
  <section class="web-section">
    <h2>{{ t('teams.invites') }}</h2>
    <p class="web-muted small">{{ t('teams.invitesText') }}</p>
    <div class="d-flex align-items-center gap-2 web-button-row">
      <IonSelect v-model="role" :label="t('teams.newInviteFor')" interface="popover" fill="outline" class="web-role-select">
        <IonSelectOption v-for="r in TEAM_ROLES" :key="r" :value="r">{{ t(`roles.${r}`) }}</IonSelectOption>
      </IonSelect>
      <IonButton :disabled="busy" @click="create">{{ t('teams.createInvite', { role: t(`roles.${role}`) }) }}</IonButton>
    </div>
    <div v-if="error" class="text-danger mt-2" role="alert">{{ error }}</div>
    <p v-if="invites?.length === 0" class="web-muted mt-2">{{ t('teams.noInvites') }}</p>
    <table v-else-if="invites" class="web-table mt-2 web-invites">
      <thead>
        <tr>
          <th>{{ t('webMembers.codeColumn') }}</th>
          <th>{{ t('teams.role') }}</th>
          <th>{{ t('webMembers.untilColumn') }}</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="i in invites" :key="i.id">
          <td class="fw-bold user-select-all text-nowrap" style="letter-spacing: 2px">{{ formatCode(i.code) }}</td>
          <td>{{ t(`roles.${i.role ?? 'archer'}`) }}</td>
          <td class="text-nowrap">{{ date(i.expires_at) }}</td>
          <td class="text-end">
            <button type="button" class="web-action web-link-button" @click="copyText(i)">{{ t('teams.copyText') }}</button>
            <button type="button" class="web-action web-link-button" @click="cancel(i)">{{ t('teams.cancelInvite') }}</button>
            <div v-if="note?.id === i.id" class="web-muted small" role="status">{{ note.text }}</div>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<style scoped>
.web-invites {
  max-width: 860px;
}
.web-role-select {
  width: 340px;
}
</style>
