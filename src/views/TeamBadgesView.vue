<script setup lang="ts">
import { alertController, IonButton } from '@ionic/vue'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import BadgeFields from '@/components/BadgeFields.vue'
import BadgeIcon from '@/components/BadgeIcon.vue'
import ErrorText from '@/components/ErrorText.vue'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { type Badge, badgeBody, badgeDraft, type BadgeDraft } from '@/lib/badges'
import { errorMessage } from '@/lib/errors'

// The badges of a team (specs/design/checklists-and-badges.md, #194): coaches make them with a name, a short description, an
// icon and a colour, and award them on the archer's page. Online only.
const { t } = useI18n()
const route = useRoute()
const { api } = useAuth()
const teamId = Number(route.params.id)

const badges = useRemote(async () => (await api.GET('/api/teams/{team_id}/badges/', { params: { path: { team_id: teamId } } })).data ?? null)
const editing = ref<BadgeDraft | null>(route.query.new === '1' ? badgeDraft() : null)
const busy = ref(false)
const error = ref<string | null>(null)

function edit(badge?: Badge) {
  error.value = null
  editing.value = badgeDraft(badge)
}

async function save() {
  const e = editing.value!
  if (!e.name.trim()) return void (error.value = t('badges.needsName'))
  busy.value = true
  error.value = null
  const body = badgeBody(e)
  try {
    const result =
      e.id === null
        ? await api.POST('/api/teams/{team_id}/badges/', { params: { path: { team_id: teamId } }, body })
        : await api.PUT('/api/badges/{id}/', { params: { path: { id: e.id } }, body })
    if (result.data) {
      editing.value = null
      badges.reload()
    } else error.value = errorMessage(result.error)
  } catch {
    error.value = t('common.serverNotReachable')
  }
  busy.value = false
}

async function remove() {
  const e = editing.value
  if (e?.id == null) return
  const holders = badges.data.value?.find((b) => b.id === e.id)?.holders.length ?? 0
  const alert = await alertController.create({
    header: t('badges.deleteHeader'),
    message: holders ? t('badges.deleteHolders', { n: holders }) : t('badges.deleteMessage'),
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      {
        text: t('common.delete'),
        role: 'destructive',
        handler: async () => {
          const { response } = await api.DELETE('/api/badges/{id}/', { params: { path: { id: e.id! } } }).catch(() => ({ response: null }))
          if (response?.ok) {
            editing.value = null
            badges.reload()
          } else error.value = t('common.nothingDeleted')
        },
      },
    ],
  })
  await alert.present()
}
</script>

<template>
  <AppPage :title="$t('badges.teamTitle')">
    <div class="screen">
      <ErrorText :message="badges.error.value" />
      <template v-if="!editing">
        <div v-if="badges.loading.value && !badges.data.value">{{ $t('common.loading') }}</div>
        <div v-for="b in badges.data.value" :key="b.id" class="d-flex align-items-center gap-3">
          <BadgeIcon :icon="b.icon" :color="b.color" :name="b.name" :size="40" />
          <div class="flex-grow-1 min-w-0">
            <div class="fw-semibold">{{ b.name }}</div>
            <div class="faint">{{ $t('badges.holders', { n: b.holders.length }) }}</div>
          </div>
          <IonButton fill="outline" size="small" @click="edit(b)">{{ $t('notes.edit') }}</IonButton>
        </div>
        <div v-if="badges.data.value?.length === 0" class="muted">{{ $t('badges.noBadges') }}</div>
        <AppButton @click="edit()">{{ $t('badges.newBadge') }}</AppButton>
        <div class="faint">{{ $t('badges.awardHint') }}</div>
      </template>
      <template v-else>
        <BadgeFields v-model="editing" />
        <ErrorText :message="error" />
        <AppButton :busy="busy" @click="save">{{ $t('common.save') }}</AppButton>
        <AppButton secondary @click="editing = null">{{ $t('common.cancel') }}</AppButton>
        <IonButton v-if="editing.id !== null" fill="clear" color="danger" @click="remove">{{ $t('badges.delete') }}</IonButton>
      </template>
    </div>
  </AppPage>
</template>
