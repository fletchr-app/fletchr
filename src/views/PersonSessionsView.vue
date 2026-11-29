<script setup lang="ts">
import { IonInfiniteScroll, IonInfiniteScrollContent, IonRefresher, IonRefresherContent, onIonViewWillEnter, type InfiniteScrollCustomEvent, type RefresherCustomEvent } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'

import AppPage from '@/components/AppPage.vue'
import SessionCard from '@/components/SessionCard.vue'
import { reachable } from '@/composables/reachability'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { useSessionSocial } from '@/composables/useSessionSocial'
import { feedRow, nextCursor } from '@/lib/feed'
import type { SessionRow } from '@/lib/session-rows'

const PAGE = 20

// All sessions of someone you do not coach, as cards: what they share with you (specs/design/one-profile.md). Behind the arrow of
// the sessions on their profile. Online only.
const route = useRoute()
const id = Number(route.params.id)
const { api } = useAuth()

const person = useRemote(async () => (await api.GET('/api/people/{user_id}/', { params: { path: { user_id: id } } })).data ?? null)
// A stranger reads but gives no thumbs up (#181).
const readOnly = computed(() => !!person.data.value && !person.data.value.relation)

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
    // Without the owner's id: a tap on the card's head would open the profile again, which is one step back.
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

void loadPage(true)
let firstVisit = true
onIonViewWillEnter(() => {
  if (firstVisit) firstVisit = false
  else {
    social.reload()
    void loadPage(true)
  }
})

async function refresh(event: RefresherCustomEvent) {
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
  <AppPage :title="person.data.value?.name || $t('person.sessions')">
    <IonRefresher slot="fixed" @ion-refresh="refresh">
      <IonRefresherContent />
    </IonRefresher>
    <div class="screen">
      <div v-if="!reachable" class="faint">{{ $t('person.offline') }}</div>
      <div v-if="readOnly" class="faint">{{ $t('person.readOnly') }}</div>
      <div v-if="done && rows.length === 0" class="faint">{{ $t('person.noSessions') }}</div>
      <SessionCard v-for="row in rows" :key="row.id" :row="row" :offline="!reachable" :read-only="readOnly" @thumb="social.thumb" />
    </div>
    <IonInfiniteScroll :disabled="done" @ion-infinite="more">
      <IonInfiniteScrollContent />
    </IonInfiniteScroll>
  </AppPage>
</template>
