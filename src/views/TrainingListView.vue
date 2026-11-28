<script setup lang="ts">
import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import { onIonViewWillEnter } from '@ionic/vue'
import { computed } from 'vue'

import ErrorText from '@/components/ErrorText.vue'
import SessionCard from '@/components/SessionCard.vue'
import SyncBanner from '@/components/SyncBanner.vue'
import { useAuth } from '@/composables/useAuth'
import { useLog } from '@/composables/useLog'
import { reachable } from '@/composables/reachability'
import { useRemote } from '@/composables/useRemote'
import { useSessionSocial } from '@/composables/useSessionSocial'
import { useTrainingVisibility } from '@/composables/useTrainingVisibility'
import { sessionRows } from '@/lib/session-rows'

const REFRESH_MS = 15000

const { api, userId, isLocal } = useAuth()
const { sessions: local, goneSessions } = useLog()
const { visibility: defaultVisibility } = useTrainingVisibility()
const remote = useRemote(async () => (isLocal.value ? [] : ((await api.GET('/api/sessions/', { params: { query: { owner: Number(userId.value) } } })).data ?? null)), {
  pollMs: REFRESH_MS,
  keepPolling: () => !isLocal.value,
  watch: [isLocal], // the screen stays alive when someone signs out: it must not keep the account's list
})

// Your name and picture for the head of each card; without an account there is none.
const me = useRemote(async () => (isLocal.value ? null : ((await api.GET('/api/me/')).data ?? null)), { watch: [isLocal] })
const name = computed(() => (me.data.value ? me.data.value.profile.name || me.data.value.email : ''))
const avatarUrl = computed(() => me.data.value?.profile.avatar_url ?? '')

// Trainings of your team with notes or photos of yours and no session of yours: they show between the sessions.
const events = useRemote(async () => (isLocal.value ? [] : ((await api.GET('/api/events/mine/', { params: { query: { archer: Number(userId.value) } } })).data ?? null)), {
  pollMs: REFRESH_MS,
  keepPolling: () => !isLocal.value,
  watch: [isLocal],
})

// Your own sessions, with thumbs and comments. Ones a coach logged for an archer (owner set) are on that archer's page.
const social = useSessionSocial()
const rows = computed(() =>
  social.apply(
    sessionRows(local.value.filter((s) => !s.owner), remote.data.value ?? [], goneSessions.value, events.data.value ?? [], Number(userId.value), isLocal.value ? undefined : defaultVisibility.value),
  ),
)
let firstVisit = true
onIonViewWillEnter(() => {
  if (firstVisit) firstVisit = false
  else social.reload() // back from a session page, where a comment may have been written
})
</script>

<template>
  <AppPage :title="$t('training.title')">
    <div class="screen">
      <SyncBanner />
      <ErrorText :message="remote.error.value" />
      <div v-if="rows.length > 0" class="cards">
        <SessionCard v-for="row in rows" :key="row.id" :row="row" :name="name" :avatar-url="avatarUrl" :offline="!reachable" @thumb="social.thumb" />
      </div>
    </div>
    <template #footer>
      <AppButton router-link="/training/new">{{ $t('training.start') }}</AppButton>
    </template>
  </AppPage>
</template>

<style scoped>
.cards {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
</style>
