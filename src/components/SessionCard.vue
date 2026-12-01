<script setup lang="ts">
import { IonButton, IonCard, IonCardContent, IonIcon } from '@ionic/vue'
import { chatbubbleOutline, globeOutline, heartOutline, lockClosedOutline, peopleOutline, thumbsUp, thumbsUpOutline } from 'ionicons/icons'
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import AchievementLine from '@/components/AchievementLine.vue'
import AppAvatar from '@/components/AppAvatar.vue'
import FaceView from '@/components/FaceView.vue'
import { getFace } from '@/lib/faces'
import type { SessionRow } from '@/lib/session-rows'
import { latestLine } from '@/lib/social'

const FACE_MAX_PX = 260

// One session as a card, like an activity in a feed: who and when, title and description, the score and the face with the
// most arrows. Everything else is on the session page, which a tap opens. A team training without a session of the archer
// shows the training and what is in it.
// With `social` (the feed): a thumb button with the count, the number of comments and the latest comment in one line.
// `readOnly`: a stranger reading a session shared with everyone, who sees the counts but gives no thumb (#181).
// A tap on the head of someone else's card opens their profile.
const props = defineProps<{ row: SessionRow; name?: string; avatarUrl?: string; offline?: boolean; readOnly?: boolean }>()
const emit = defineEmits<{ thumb: [row: SessionRow] }>()
const latest = computed(() => (props.row.social ? latestLine(props.row.social) : ''))
const router = useRouter()
const toComments = () => void router.push(`${props.row.to}?comments=1`)
const toPerson = () => props.row.person?.id && void router.push(`/archers/${props.row.person.id}`)

const face = computed(() => (props.row.face ? getFace(props.row.face.face) : undefined))
// A teammate's row brings its owner; the archer's own rows take the name and picture the list passes.
const who = computed(() => props.row.person ?? { name: props.name ?? '', avatarUrl: props.avatarUrl ?? '' })
const when = computed(() => new Date(props.row.started_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }))
</script>

<template>
  <IonCard :router-link="row.to" button class="session-card">
    <IonCardContent class="d-flex flex-column gap-2">
      <div class="d-flex align-items-center gap-2">
        <AppAvatar v-if="who.name" :name="who.name" :url="who.avatarUrl" :size="36" @click.stop.prevent="toPerson" />
        <div class="flex-grow-1 min-w-0">
          <div v-if="who.name" class="fw-semibold text-truncate" @click.stop.prevent="toPerson">{{ who.name }}</div>
          <div class="faint meta">
            {{ when }}{{ row.location ? ` · ${row.location}` : '' }}
            <template v-if="!row.finished"> · {{ $t('training.inProgress') }}</template>
          </div>
        </div>
        <IonIcon v-if="row.visibility === 'me'" :icon="lockClosedOutline" :aria-label="$t('visibility.private')" :title="$t('visibility.private')" />
        <IonIcon v-else-if="row.visibility === 'team'" :icon="peopleOutline" :aria-label="$t('visibility.shared')" :title="$t('visibility.shared')" />
        <IonIcon v-else-if="row.visibility === 'friends'" :icon="heartOutline" :aria-label="$t('visibility.sharedFriends')" :title="$t('visibility.sharedFriends')" />
        <IonIcon v-else-if="row.visibility === 'everyone'" :icon="globeOutline" :aria-label="$t('visibility.sharedEveryone')" :title="$t('visibility.sharedEveryone')" />
      </div>

      <div>
        <h2 class="card-title">{{ row.title || ('text' in row.fallback ? row.fallback.text : $t(row.fallback.key)) }}</h2>
        <div v-if="row.description" class="description">{{ row.description }}</div>
      </div>

      <div v-if="row.event" class="faint">{{ $t('event.counts', { notes: $t('count.notes', row.event.notes), media: $t('count.media', row.event.media) }) }}</div>
      <div v-else-if="row.ends > 0" class="score">{{ row.maxPoints ? $t('training.score', { points: row.points, max: row.maxPoints }) : $t('count.points', row.points) }}</div>
      <div v-else-if="row.arrows > 0" class="score">{{ $t('count.arrows', row.arrows) }}</div>

      <AchievementLine v-if="row.achievements?.length" :keys="row.achievements" />

      <FaceView v-if="face && row.face" :face="face" :shots="row.face.shots" :max-height="FACE_MAX_PX" />

      <template v-if="row.social">
        <div v-if="latest" class="latest text-truncate" @click.stop.prevent="toComments">{{ latest }}</div>
        <div class="d-flex align-items-center gap-3 social">
          <IonButton
            fill="clear"
            size="small"
            class="thumb"
            :disabled="offline || readOnly"
            :aria-pressed="row.social.mine"
            :aria-label="$t(row.social.mine ? 'social.thumbTakeBack' : 'social.thumbGive')"
            @click.stop.prevent="emit('thumb', row)"
          >
            <IonIcon slot="start" :icon="row.social.mine ? thumbsUp : thumbsUpOutline" />
            {{ row.social.thumbs }}
          </IonButton>
          <IonButton fill="clear" size="small" class="faint" :aria-label="$t('count.comments', row.social.comments)" @click.stop.prevent="toComments">
            <IonIcon slot="start" :icon="chatbubbleOutline" />
            {{ row.social.comments }}
          </IonButton>
        </div>
      </template>
    </IonCardContent>
  </IonCard>
</template>

<style scoped>
.session-card {
  margin: 0;
  --color: var(--ion-text-color); /* Ionic draws card text in a grey step */
}
.card-title {
  font-size: 1.25rem;
  font-weight: 600;
  margin: 0;
}
.description {
  white-space: pre-wrap;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.score {
  font-size: 1.25rem;
  font-weight: 600;
}
.meta {
  font-size: 0.875rem;
}
.min-w-0 {
  min-width: 0;
}
.latest {
  font-size: 0.875rem;
}
.social {
  margin: -0.5rem 0 -0.5rem -0.75rem; /* the clear button brings its own padding */
}
.social > ion-button {
  flex: none; /* main.css stretches buttons in a row */
}
</style>
