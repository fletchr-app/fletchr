<script setup lang="ts">
import {
  IonFab,
  IonFabButton,
  IonIcon,
  IonInfiniteScroll,
  IonInfiniteScrollContent,
  IonItem,
  IonRefresher,
  IonRefresherContent,
  onIonViewWillEnter,
  type InfiniteScrollCustomEvent,
  type RefresherCustomEvent,
} from '@ionic/vue'
import { add } from 'ionicons/icons'
import { computed, ref, watch } from 'vue'

import AppPage from '@/components/AppPage.vue'
import HomeworkToday from '@/components/HomeworkToday.vue'
import SessionCard from '@/components/SessionCard.vue'
import SyncBanner from '@/components/SyncBanner.vue'
import { reachable } from '@/composables/reachability'
import { useAchievements } from '@/composables/useAchievements'
import { useAuth } from '@/composables/useAuth'
import { useHomework } from '@/composables/useHomework'
import { useLog } from '@/composables/useLog'
import { useRemote } from '@/composables/useRemote'
import { useSessionSocial } from '@/composables/useSessionSocial'
import { useTrainingVisibility } from '@/composables/useTrainingVisibility'
import { feedRow, mergeFeed, nextCursor } from '@/lib/feed'
import { sessionRows, type SessionRow } from '@/lib/session-rows'

const PAGE = 20

// Start: the archer's own sessions (from the device, so they show offline and before they are sent) and the sessions
// teammates shared with the team, newest first. A tap opens the session; the plus button starts a new one.
const { api, userId, isLocal } = useAuth()
const { sessions: local, goneSessions } = useLog()
const { visibility: defaultVisibility } = useTrainingVisibility()

// Your name and picture for the head of your own cards; without an account there is none.
const me = useRemote(async () => (isLocal.value ? null : ((await api.GET('/api/me/')).data ?? null)), { watch: [isLocal] })
const name = computed(() => (me.data.value ? me.data.value.profile.name || me.data.value.email : ''))
const avatarUrl = computed(() => me.data.value?.profile.avatar_url ?? '')

// Your sessions the server has and this device does not (another phone, before a reinstall).
const remote = useRemote(async () => (isLocal.value ? [] : ((await api.GET('/api/sessions/', { params: { query: { owner: Number(userId.value) } } })).data ?? null)), {
  watch: [isLocal],
})
const achievements = useAchievements()
const homework = useHomework()
const own = computed(() =>
  sessionRows(local.value.filter((s) => !s.owner), remote.data.value ?? [], goneSessions.value, [], Number(userId.value), isLocal.value ? undefined : defaultVisibility.value).map(
    (r) => ({ ...r, achievements: achievements.bySession.value[r.id] }),
  ),
)

// Teammates' sessions, page by page. Not kept on the device: offline the feed shows your own sessions only.
const others = ref<SessionRow[]>([])
const cursor = ref<string | null>(null)
const done = ref(false)
const offline = ref(false)
let generation = 0

async function loadPage(reset: boolean) {
  if (isLocal.value) {
    others.value = []
    done.value = true
    return
  }
  const mine = reset ? ++generation : generation
  try {
    const { data } = await api.GET('/api/feed/', { params: { query: { limit: PAGE, ...(reset || !cursor.value ? {} : { cursor: cursor.value }) } } })
    if (mine !== generation || !data) return
    const rows = data.results.map(feedRow)
    others.value = reset ? rows : [...others.value, ...rows]
    cursor.value = nextCursor(data.next)
    done.value = cursor.value === null
    offline.value = false
  } catch {
    if (mine === generation) offline.value = true
  }
}

// Friend requests waiting for an answer: without push (#180) this line is how someone learns of one.
const friends = useRemote(async () => (isLocal.value ? null : ((await api.GET('/api/friends/')).data ?? null)), { watch: [isLocal] })
const requests = computed(() => (isLocal.value ? 0 : (friends.data.value?.received.length ?? 0)))

// Thumbs and comments on the cards.
const social = useSessionSocial()
const rows = computed(() => social.apply(mergeFeed(own.value, others.value)))

function reloadAll() {
  void loadPage(true)
  remote.reload()
  me.reload()
  social.reload()
  void achievements.refresh()
  friends.reload()
  void homework.pull()
}

void loadPage(true)
watch(isLocal, () => void loadPage(true)) // the screen stays alive when someone signs out: it must not keep the account's feed
watch(reachable, (now, before) => now && !before && offline.value && void loadPage(true))
let firstVisit = true
onIonViewWillEnter(() => {
  if (firstVisit) firstVisit = false
  else reloadAll()
})

async function refresh(event: RefresherCustomEvent) {
  await loadPage(true)
  remote.reload()
  social.reload()
  friends.reload()
  void homework.pull()
  await event.target.complete()
}

async function more(event: InfiniteScrollCustomEvent) {
  await loadPage(false)
  await event.target.complete()
}
</script>

<template>
  <AppPage :title="$t('feed.title')" :back="false">
    <IonRefresher slot="fixed" @ion-refresh="refresh">
      <IonRefresherContent />
    </IonRefresher>
    <div class="screen">
      <SyncBanner />
      <div v-if="offline" class="faint">{{ $t('feed.offline') }}</div>
      <IonItem v-if="requests" router-link="/friends" lines="none" class="requests">{{ $t('count.friendRequests', requests) }}</IonItem>
      <HomeworkToday />
      <div v-if="rows.length === 0" class="faint">{{ $t('feed.empty') }}</div>
      <SessionCard v-for="row in rows" :key="row.id" :row="row" :name="name" :avatar-url="avatarUrl" :offline="!reachable" @thumb="social.thumb" />
    </div>
    <IonInfiniteScroll :disabled="done" @ion-infinite="more">
      <IonInfiniteScrollContent />
    </IonInfiniteScroll>
    <IonFab slot="fixed" vertical="bottom" horizontal="end">
      <IonFabButton router-link="/training/new" :aria-label="$t('training.start')">
        <IonIcon :icon="add" />
      </IonFabButton>
    </IonFab>
  </AppPage>
</template>
