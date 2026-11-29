<script setup lang="ts">
import { IonButton, IonInfiniteScroll, IonInfiniteScrollContent, IonRefresher, IonRefresherContent, onIonViewWillEnter, type InfiniteScrollCustomEvent, type RefresherCustomEvent } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'

import AppAvatar from '@/components/AppAvatar.vue'
import AppPage from '@/components/AppPage.vue'
import ErrorText from '@/components/ErrorText.vue'
import SessionCard from '@/components/SessionCard.vue'
import { reachable } from '@/composables/reachability'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { useSessionSocial } from '@/composables/useSessionSocial'
import { errorMessage } from '@/lib/errors'
import { feedRow, nextCursor } from '@/lib/feed'
import type { SessionRow } from '@/lib/session-rows'

const PAGE = 20

// Someone's profile as a teammate, a friend or a stranger sees it (specs/design/person-profile.md): name and picture,
// where you stand, and the sessions they share with you, as cards. A coach of the archer gets the coach view instead
// (`/archers/:id` sends everyone else here). Online only, like the Friends screen.
const route = useRoute()
const id = Number(route.params.id)
const { api } = useAuth()
const path = { params: { path: { user_id: id } } }

const missing = ref(false)
const person = useRemote(async () => {
  const { data, response } = await api.GET('/api/people/{user_id}/', path)
  missing.value = response.status === 404
  return data ?? null
})
// A stranger reads sessions shared with everyone but gives no thumb and writes no comment (#181).
const readOnly = computed(() => !!person.data.value && person.data.value.relation === null)

const sessions = ref<SessionRow[]>([])
const cursor = ref<string | null>(null)
const done = ref(false)
let generation = 0

async function loadPage(reset: boolean) {
  const mine = reset ? ++generation : generation
  try {
    const query = { limit: PAGE, ...(reset || !cursor.value ? {} : { cursor: cursor.value }) }
    const { data } = await api.GET('/api/people/{user_id}/sessions/', { params: { path: { user_id: id }, query } })
    if (mine !== generation) return
    if (!data) {
      done.value = true
      return
    }
    // Without the owner's id: a tap on the card's head would open this page again.
    const rows = data.results.map(feedRow).map((r) => ({ ...r, person: r.person && { name: r.person.name, avatarUrl: r.person.avatarUrl } }))
    sessions.value = reset ? rows : [...sessions.value, ...rows]
    cursor.value = nextCursor(data.next)
    done.value = cursor.value === null
  } catch {
    if (mine === generation) done.value = true
  }
}

const social = useSessionSocial()
const rows = computed(() => social.apply(sessions.value))

const error = ref('')
async function act(run: () => Promise<{ error?: unknown; response: Response }>) {
  error.value = ''
  try {
    const { error: failure, response } = await run()
    if (!response.ok) error.value = errorMessage(failure)
    person.reload()
  } catch {
    error.value = errorMessage(undefined)
  }
}
const ask = () => act(() => api.POST('/api/friends/requests/', { body: { user: id } }))
function answer(accept: boolean) {
  const request = person.data.value?.request
  if (request == null) return
  const p = { params: { path: { request_id: request } } }
  void act(() => (accept ? api.POST('/api/friends/requests/{request_id}/accept/', p) : api.DELETE('/api/friends/requests/{request_id}/', p)))
}

void loadPage(true)
let firstVisit = true
onIonViewWillEnter(() => {
  if (firstVisit) firstVisit = false
  else {
    person.reload()
    social.reload()
    void loadPage(true)
  }
})

async function refresh(event: RefresherCustomEvent) {
  person.reload()
  social.reload()
  await loadPage(true)
  await event.target.complete()
}

async function more(event: InfiniteScrollCustomEvent) {
  await loadPage(false)
  await event.target.complete()
}
</script>

<template>
  <AppPage :title="person.data.value?.name || $t('person.title')">
    <IonRefresher slot="fixed" @ion-refresh="refresh">
      <IonRefresherContent />
    </IonRefresher>
    <div class="screen">
      <div v-if="!reachable" class="faint">{{ $t('person.offline') }}</div>
      <div v-if="missing" class="faint">{{ $t('person.notFound') }}</div>
      <template v-else-if="person.data.value">
        <div class="d-flex align-items-center gap-3">
          <AppAvatar :name="person.data.value.name" :url="person.data.value.avatar_url" :size="72" />
          <div class="flex-grow-1 min-w-0">
            <h2 class="m-0 text-truncate">{{ person.data.value.name }}</h2>
            <div v-if="person.data.value.relation && person.data.value.relation !== 'me'" class="faint">{{ $t(`person.relation.${person.data.value.relation}`) }}</div>
          </div>
        </div>
        <div class="d-flex gap-2">
          <IonButton v-if="person.data.value.state === 'none' && person.data.value.can_ask" size="small" @click="ask">{{ $t('friends.ask') }}</IonButton>
          <template v-else-if="person.data.value.state === 'received'">
            <IonButton size="small" @click="answer(true)">{{ $t('friends.accept') }}</IonButton>
            <IonButton size="small" fill="outline" @click="answer(false)">{{ $t('friends.decline') }}</IonButton>
          </template>
          <IonButton v-else-if="person.data.value.state === 'sent'" size="small" fill="outline" @click="answer(false)">{{ $t('friends.takeBack') }}</IonButton>
        </div>
        <ErrorText :message="error" />

        <h3 class="h6 m-0">{{ $t('person.sessions') }}</h3>
        <div v-if="readOnly" class="faint">{{ $t('person.readOnly') }}</div>
        <div v-if="done && rows.length === 0" class="faint">{{ $t('person.noSessions') }}</div>
        <SessionCard v-for="row in rows" :key="row.id" :row="row" :offline="!reachable" :read-only="readOnly" @thumb="social.thumb" />
      </template>
      <ErrorText v-else-if="person.error.value" :message="person.error.value" />
    </div>
    <IonInfiniteScroll :disabled="done" @ion-infinite="more">
      <IonInfiniteScrollContent />
    </IonInfiniteScroll>
  </AppPage>
</template>
