<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRoute } from 'vue-router'

import type { components } from '@/lib/api-types'
import { eventTitle } from '@/lib/schedule'

import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

type Event = components['schemas']['Event']
type EventArcher = components['schemas']['EventArcher']
type Note = components['schemas']['Note']
type Media = components['schemas']['Media']

// One training of a team (#204), read only: who took part (what they linked to it), and the notes, photos and videos of it that
// this coach may read. Writing notes and putting them into a session stays in the app.
const props = defineProps<{ team: number; event: string }>()
const { t, locale } = useI18n()
const route = useRoute()
const { api } = useWebAuth()
const backMonth = typeof route.query.month === 'string' ? route.query.month : undefined

const event = ref<Event | null>(null)
const archers = ref<EventArcher[] | null>(null)
const notes = ref<Note[] | null>(null)
const media = ref<Media[] | null>(null)
const error = ref<string | null>(null)

async function loadAll() {
  const path = { event_id: props.event }
  const [e, a, n, m] = await Promise.all([
    load(() => api.GET('/api/events/{event_id}/', { params: { path } })),
    load(() => api.GET('/api/events/{event_id}/archers/', { params: { path } })),
    load(() => api.GET('/api/notes/', { params: { query: { event: props.event } } })),
    load(() => api.GET('/api/media/', { params: { query: { event: props.event } } })),
  ])
  const failed = [e, a, n, m].find((r) => 'error' in r)
  error.value = failed && 'error' in failed ? failed.error : null
  if ('data' in e) event.value = e.data
  if ('data' in a) archers.value = a.data
  if ('data' in n) notes.value = [...n.data].sort((x, y) => (x.at ?? x.created_at).localeCompare(y.at ?? y.created_at))
  if ('data' in m) media.value = [...m.data].sort((x, y) => x.taken_at.localeCompare(y.taken_at))
}

const title = computed(() => {
  if (!event.value) return t('event.title')
  const name = eventTitle(event.value)
  return name.startsWith('event.kind.') ? t(name) : name
})
const dateTime = (iso: string) => new Date(iso).toLocaleString(locale.value, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' })
const clock = (iso: string) => new Date(iso).toLocaleTimeString(locale.value, { hour: '2-digit', minute: '2-digit' })
const short = (iso: string) => new Date(iso).toLocaleString(locale.value, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
const sameDay = (a: string, b: string) => new Date(a).toDateString() === new Date(b).toDateString()
const when = computed(() => {
  const e = event.value
  return e ? `${dateTime(e.start)} – ${sameDay(e.start, e.end) ? clock(e.end) : dateTime(e.end)}` : ''
})
const visibility = (n: Note) => (n.visibility ? t(`notes.${n.visibility === 'coach_only' ? 'coachOnly' : n.visibility}`) : '')
const noteMeta = (n: Note) => [n.archer_name, n.author_name && n.author_name !== n.archer_name ? t('webSchedule.by', { name: n.author_name }) : '', short(n.at ?? n.created_at), visibility(n)].filter(Boolean).join(' · ')

// A photo or video opens large over the page; Escape or a click outside closes it.
const shown = ref<Media | null>(null)
const closeOnEscape = (e: KeyboardEvent) => {
  if (e.key === 'Escape') shown.value = null
}
onMounted(() => window.addEventListener('keydown', closeOnEscape))
onUnmounted(() => window.removeEventListener('keydown', closeOnEscape))

watch(
  () => props.event,
  () => {
    event.value = archers.value = notes.value = media.value = null
    shown.value = null
    void loadAll()
  },
  { immediate: true },
)
</script>

<template>
  <RouterLink :to="{ name: 'schedule', params: { team }, query: backMonth ? { month: backMonth } : {} }" class="web-back">← {{ t('schedule.agenda') }}</RouterLink>
  <header class="web-page-head">
    <h1>{{ title }}</h1>
    <template v-if="event">
      <div :class="{ 'text-decoration-line-through': event.cancelled }">{{ when }}</div>
      <div class="web-muted">{{ [t(`event.kind.${event.kind}`), event.team_name, event.location].filter(Boolean).join(' · ') }}</div>
      <div v-if="event.cancelled" class="text-danger">{{ t('schedule.cancelled') }}</div>
    </template>
  </header>
  <div v-if="error" class="text-danger mb-2" role="alert">{{ error }}</div>
  <p v-if="!event && !error" class="web-muted">{{ t('common.loading') }}</p>

  <template v-if="event">
    <section class="web-section">
      <h2>{{ t('event.archers') }}</h2>
      <p v-if="archers?.length === 0" class="web-muted">{{ t('event.nobody') }}</p>
      <table v-else-if="archers" class="web-table web-event-archers">
        <thead>
          <tr>
            <th>{{ t('account.name') }}</th>
            <th class="num">{{ t('webSchedule.sessionsColumn') }}</th>
            <th class="num">{{ t('event.notes') }}</th>
            <th class="num">{{ t('webSchedule.mediaColumn') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="a in archers" :key="a.user_id">
            <td>
              <RouterLink :to="{ name: 'team-stats-archer', params: { team, archer: a.user_id } }" class="web-row-link">{{ a.name }}</RouterLink>
              <span v-if="a.managed" class="web-muted small"> · {{ t('teams.noAccount') }}</span>
            </td>
            <td class="num">{{ a.sessions.length }}</td>
            <td class="num">{{ a.notes }}</td>
            <td class="num">{{ a.media }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section class="web-section">
      <h2>{{ t('event.notes') }}</h2>
      <p v-if="notes?.length === 0" class="web-muted">{{ t('event.noNotes') }}</p>
      <div v-for="n in notes" :key="n.id" class="web-note">
        <div class="small web-muted">{{ noteMeta(n) }}</div>
        <div class="web-note-body">{{ n.body }}</div>
        <a v-if="n.picture" :href="n.picture.file_url" target="_blank" rel="noopener"><img :src="n.picture.thumbnail_url" alt="" class="web-note-picture" /></a>
      </div>
    </section>

    <section class="web-section">
      <h2>{{ t('event.media') }}</h2>
      <p v-if="media?.length === 0" class="web-muted">{{ t('event.noMedia') }}</p>
      <div class="web-media-grid">
        <button v-for="m in media" :key="m.id" type="button" class="web-media" :title="[m.owner_name, short(m.taken_at)].join(' · ')" @click="shown = m">
          <img :src="m.thumbnail_url" alt="" loading="lazy" />
          <span v-if="m.kind === 'video'" class="web-media-play" aria-hidden="true">▶</span>
          <span class="web-media-name">{{ m.owner_name }}</span>
        </button>
      </div>
    </section>
  </template>

  <div v-if="shown" class="web-lightbox" role="dialog" :aria-label="shown.owner_name" @click.self="shown = null">
    <figure>
      <video v-if="shown.kind === 'video'" :src="shown.file_url" controls autoplay playsinline />
      <img v-else :src="shown.file_url" alt="" />
      <figcaption>
        {{ [shown.owner_name, short(shown.taken_at), shown.note].filter(Boolean).join(' · ') }}
        <button type="button" class="web-action web-link-button" @click="shown = null">{{ t('common.close') }}</button>
      </figcaption>
    </figure>
  </div>
</template>

<style scoped>
.web-event-archers {
  max-width: 700px;
}
.web-note {
  max-width: 760px;
  padding: 10px 0;
  border-bottom: 1px solid var(--ion-color-step-150, rgba(127, 127, 127, 0.25));
}
.web-note-body {
  white-space: pre-line;
}
.web-note-picture {
  margin-top: 6px;
  max-width: 220px;
  max-height: 160px;
  border-radius: 4px;
}
.web-media-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 8px;
  max-width: 1000px;
}
.web-media {
  position: relative;
  padding: 0;
  border: none;
  background: none;
  cursor: zoom-in;
}
.web-media img {
  width: 100%;
  aspect-ratio: 1;
  object-fit: cover;
  border-radius: 4px;
  display: block;
}
.web-media-play {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  font-size: 1.8rem;
  color: #fff;
  text-shadow: 0 0 6px rgba(0, 0, 0, 0.7);
}
.web-media-name {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 2px 6px;
  font-size: 0.75rem;
  color: #fff;
  text-align: left;
  background: linear-gradient(transparent, rgba(0, 0, 0, 0.6));
  border-radius: 0 0 4px 4px;
}
.web-lightbox {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.8);
}
.web-lightbox figure {
  margin: 0;
  max-width: 92vw;
  max-height: 92vh;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.web-lightbox img,
.web-lightbox video {
  max-width: 92vw;
  max-height: calc(92vh - 40px);
  object-fit: contain;
}
.web-lightbox figcaption {
  color: #fff;
}
</style>
