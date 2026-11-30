<script setup lang="ts">
import { IonButton, IonItem, IonLabel, IonList, IonListHeader, IonSearchbar, onIonViewWillEnter } from '@ionic/vue'
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import AppAvatar from '@/components/AppAvatar.vue'
import AppPage from '@/components/AppPage.vue'
import ErrorText from '@/components/ErrorText.vue'
import { reachable } from '@/composables/reachability'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { errorMessage } from '@/lib/errors'
import { canSearch, type Person, withoutRequest, withPerson } from '@/lib/friends'

// Friends (specs/design/friends.md): search by name, requests received and sent, the friends. Online only, like comments.
const { api } = useAuth()
const router = useRouter()
const open = (person: Person) => void router.push(`/archers/${person.id}`)
const lists = useRemote(async () => (await api.GET('/api/friends/')).data ?? null)
const query = ref('')
const results = ref<Person[] | null>(null)
const error = ref('')
let generation = 0

async function search(value: string) {
  query.value = value
  const mine = ++generation
  if (!canSearch(value)) {
    results.value = null
    return
  }
  try {
    const { data } = await api.GET('/api/people/', { params: { query: { q: value } } })
    if (mine === generation) results.value = data ?? []
  } catch {
    if (mine === generation) results.value = null
  }
}

/** Runs an action; on success the lists load again and a result row shows what changed. */
async function act(run: () => Promise<{ data?: unknown; error?: unknown; response: Response }>, update: (people: Person[]) => Person[]) {
  error.value = ''
  try {
    const { error: failure, response } = await run()
    if (!response.ok) {
      error.value = errorMessage(failure)
      return
    }
    if (results.value) results.value = update(results.value)
    lists.reload()
  } catch {
    error.value = errorMessage(undefined)
  }
}

function ask(person: Person) {
  let changed: Person | undefined
  void act(
    async () => {
      const res = await api.POST('/api/friends/requests/', { body: { user: person.id } })
      changed = res.data
      return res
    },
    (people) => (changed ? withPerson(people, changed) : people),
  )
}

function accept(person: Person) {
  if (person.request === null) return
  const path = { params: { path: { request_id: person.request } } }
  void act(() => api.POST('/api/friends/requests/{request_id}/accept/', path), (people) => withPerson(people, { ...person, state: 'friend' }))
}

function drop(person: Person) {
  if (person.request === null) return
  const path = { params: { path: { request_id: person.request } } }
  void act(() => api.DELETE('/api/friends/requests/{request_id}/', path), (people) => withoutRequest(people, person.id))
}

let firstVisit = true
onIonViewWillEnter(() => {
  if (firstVisit) firstVisit = false
  else lists.reload()
})
</script>

<template>
  <AppPage :title="$t('friends.title')">
    <div class="screen">
      <div class="faint">{{ $t('friends.explain') }}</div>
      <div v-if="!reachable" class="faint">{{ $t('friends.offline') }}</div>
      <IonSearchbar :value="query" :placeholder="$t('friends.search')" :debounce="300" @ion-input="search($event.detail.value ?? '')" />
      <div class="faint">{{ $t('friends.searchHint') }}</div>
      <ErrorText :message="error" />

      <IonList v-if="results" inset>
        <div v-if="results.length === 0" class="faint px-3 py-2">{{ $t('friends.noResults') }}</div>
        <IonItem v-for="p in results" :key="p.id" button :detail="false" @click="open(p)">
          <AppAvatar slot="start" :name="p.name" :url="p.avatar_url" :size="32" />
          <IonLabel>{{ p.name }}</IonLabel>
          <IonButton v-if="p.state === 'none'" slot="end" size="small" @click.stop="ask(p)">{{ $t('friends.ask') }}</IonButton>
          <IonButton v-else-if="p.state === 'received'" slot="end" size="small" @click.stop="accept(p)">{{ $t('friends.accept') }}</IonButton>
          <IonButton v-else-if="p.state === 'sent'" slot="end" size="small" fill="outline" @click.stop="drop(p)">{{ $t('friends.takeBack') }}</IonButton>
          <span v-else slot="end" class="faint">{{ $t('friends.friend') }}</span>
        </IonItem>
      </IonList>

      <template v-if="lists.data.value">
        <IonList v-if="lists.data.value.received.length" inset>
          <IonListHeader>{{ $t('friends.received') }}</IonListHeader>
          <IonItem v-for="p in lists.data.value.received" :key="p.id" button :detail="false" @click="open(p)">
            <AppAvatar slot="start" :name="p.name" :url="p.avatar_url" :size="32" />
            <IonLabel>{{ p.name }}</IonLabel>
            <IonButton slot="end" size="small" fill="outline" @click.stop="drop(p)">{{ $t('friends.decline') }}</IonButton>
            <IonButton slot="end" size="small" @click.stop="accept(p)">{{ $t('friends.accept') }}</IonButton>
          </IonItem>
        </IonList>
        <IonList v-if="lists.data.value.sent.length" inset>
          <IonListHeader>{{ $t('friends.sent') }}</IonListHeader>
          <IonItem v-for="p in lists.data.value.sent" :key="p.id" button :detail="false" @click="open(p)">
            <AppAvatar slot="start" :name="p.name" :url="p.avatar_url" :size="32" />
            <IonLabel>{{ p.name }}</IonLabel>
            <IonButton slot="end" size="small" fill="outline" @click.stop="drop(p)">{{ $t('friends.takeBack') }}</IonButton>
          </IonItem>
        </IonList>
        <IonList inset>
          <IonListHeader>{{ $t('friends.list') }}</IonListHeader>
          <div v-if="lists.data.value.friends.length === 0" class="faint px-3 py-2">{{ $t('friends.none') }}</div>
          <IonItem v-for="p in lists.data.value.friends" :key="p.id" button :detail="false" @click="open(p)">
            <AppAvatar slot="start" :name="p.name" :url="p.avatar_url" :size="32" />
            <IonLabel>{{ p.name }}</IonLabel>
          </IonItem>
        </IonList>
      </template>
      <ErrorText v-else-if="lists.error.value" :message="lists.error.value" />
    </div>
  </AppPage>
</template>
