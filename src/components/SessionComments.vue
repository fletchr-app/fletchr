<script setup lang="ts">
import { alertController, IonButton, IonIcon, IonTextarea } from '@ionic/vue'
import { thumbsUp, thumbsUpOutline, trashOutline } from 'ionicons/icons'
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import AppAvatar from '@/components/AppAvatar.vue'
import AppButton from '@/components/AppButton.vue'
import ErrorText from '@/components/ErrorText.vue'
import { reachable } from '@/composables/reachability'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { errorMessage } from '@/lib/errors'

const MAX = 1000

// Thumbs up and comments under a session (specs/design/thumbs-comments.md). Online only: nothing of it is kept on the phone.
// `focus` scrolls here once loaded (opened from a card's comment line or a notification).
const props = defineProps<{ sessionId: string; focus?: boolean }>()
const { t } = useI18n()
const { api } = useAuth()
const path = { params: { path: { session_id: props.sessionId } } }

const thumbs = useRemote(async () => (await api.GET('/api/sessions/{session_id}/thumbs/', path)).data ?? null)
const comments = useRemote(async () => (await api.GET('/api/sessions/{session_id}/comments/', path)).data ?? null)
const text = ref('')
const busy = ref(false)
const error = ref('')
const root = ref<HTMLElement | null>(null)
const router = useRouter()
// The author's profile, when the server sent the id (only when the name is shown).
const toAuthor = (id: number | null | undefined) => id && void router.push(`/archers/${id}`)

const offline = computed(() => !reachable.value)
const names = computed(() => thumbs.data.value?.names.join(', ') ?? '')
const given = computed(() => thumbs.data.value?.mine ?? false)
const thumbCount = computed(() => thumbs.data.value?.thumbs ?? 0)
// A stranger reading a session shared with everyone reads only (#181).
const canReact = computed(() => thumbs.data.value?.can_react ?? true)

async function toggleThumb() {
  error.value = ''
  const giving = !given.value
  try {
    const call = giving ? api.PUT('/api/sessions/{session_id}/thumb/', path) : api.DELETE('/api/sessions/{session_id}/thumb/', path)
    const { data, error: e } = await call
    if (!data) return void (error.value = errorMessage(e))
    if (thumbs.data.value) thumbs.data.value = { ...thumbs.data.value, ...data }
    thumbs.reload()
  } catch {
    error.value = errorMessage(undefined)
  }
}

async function send() {
  const body = text.value.trim()
  if (!body) return
  busy.value = true
  error.value = ''
  try {
    const { data, error: e } = await api.POST('/api/sessions/{session_id}/comments/', { ...path, body: { text: body } })
    if (!data) return void (error.value = errorMessage(e))
    text.value = ''
    comments.reload()
  } catch {
    error.value = errorMessage(undefined)
  } finally {
    busy.value = false
  }
}

async function remove(id: string) {
  const alert = await alertController.create({
    header: t('social.deleteHeader'),
    message: t('social.deleteMessage'),
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      {
        text: t('common.delete'),
        role: 'destructive',
        handler: async () => {
          try {
            const { response } = await api.DELETE('/api/comments/{comment_id}/', { params: { path: { comment_id: id } } })
            if (!response.ok) error.value = errorMessage(undefined)
          } catch {
            error.value = errorMessage(undefined)
          }
          comments.reload()
        },
      },
    ],
  })
  await alert.present()
}

if (props.focus) {
  const stop = watch(
    () => comments.data.value,
    async (list) => {
      if (!list) return
      stop()
      await nextTick()
      root.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    },
  )
}
</script>

<template>
  <section ref="root" class="d-flex flex-column gap-2">
    <h3 class="h6 m-0">{{ $t('social.title') }}</h3>
    <div v-if="offline" class="faint">{{ $t('social.offline') }}</div>
    <template v-if="comments.data.value">
      <div class="d-flex align-items-center gap-2 thumb-row">
        <IonButton fill="outline" size="small" :disabled="offline || !canReact" :aria-pressed="given" @click="toggleThumb">
          <IonIcon slot="start" :icon="given ? thumbsUp : thumbsUpOutline" />
          {{ $t('social.thumb') }} · {{ thumbCount }}
        </IonButton>
      </div>
      <div v-if="names" class="faint">{{ $t('social.thumbsFrom', { names }) }}</div>
      <div v-for="c in comments.data.value" :key="c.id" class="d-flex gap-2 align-items-start comment">
        <AppAvatar :name="c.author_name" :url="c.author_avatar_url" :size="32" @click="toAuthor(c.author_id)" />
        <div class="flex-grow-1 min-w-0">
          <div>
            <span class="fw-semibold" @click="toAuthor(c.author_id)">{{ c.author_name }}</span>
            <span class="faint small"> · {{ new Date(c.created_at).toLocaleString(undefined, { dateStyle: 'short', timeStyle: 'short' }) }}</span>
          </div>
          <div class="text-pre">{{ c.text }}</div>
        </div>
        <IonButton v-if="c.can_delete" fill="clear" size="small" :disabled="offline" :aria-label="$t('common.delete')" @click="remove(c.id)">
          <IonIcon slot="icon-only" :icon="trashOutline" />
        </IonButton>
      </div>
      <div v-if="comments.data.value.length === 0" class="faint">{{ $t('social.none') }}</div>
      <div v-if="!canReact" class="faint">{{ $t('person.readOnly') }}</div>
      <IonTextarea
        v-if="canReact"
        v-model="text"
        :placeholder="$t('social.placeholder')"
        :maxlength="MAX"
        :counter="text.length > MAX - 100"
        :disabled="offline"
        auto-grow
        fill="outline"
        :rows="2"
      />
      <AppButton v-if="canReact" :disabled="offline || busy || !text.trim()" @click="send">{{ $t('social.send') }}</AppButton>
    </template>
    <div v-else-if="comments.loading.value" class="faint">{{ $t('common.loading') }}</div>
    <div v-else-if="!offline" class="faint">{{ $t('social.notYet') }}</div>
    <ErrorText :message="error" />
  </section>
</template>

<style scoped>
.thumb-row > ion-button,
.comment > ion-button {
  flex: none; /* main.css stretches buttons in a row */
}
.min-w-0 {
  min-width: 0;
}
</style>
