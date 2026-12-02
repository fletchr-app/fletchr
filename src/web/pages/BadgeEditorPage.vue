<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { onBeforeRouteLeave, useRouter } from 'vue-router'

import BadgeFields from '@/components/BadgeFields.vue'
import { type Badge, badgeBody, badgeDraft, type BadgeDraft } from '@/lib/badges'

import { confirm } from '../confirm'
import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

// Create or edit a badge with the same fields as the app. Leaving with unsaved changes asks first, as the checklist editor.
const props = defineProps<{ team: number; badge?: number }>()
const { t } = useI18n()
const router = useRouter()
const { api } = useWebAuth()

const draft = ref<BadgeDraft | null>(props.badge === undefined ? badgeDraft() : null)
const holders = ref(0)
const signature = (d: BadgeDraft | null) => (d ? JSON.stringify(badgeBody(d)) : '')
const saved = ref(signature(draft.value))
const busy = ref(false)
const error = ref<string | null>(null)
const loadError = ref<string | null>(null)
const dirty = computed(() => draft.value !== null && signature(draft.value) !== saved.value)

if (props.badge !== undefined) {
  // There is no route for one badge; it comes from the team's list.
  void load(() => api.GET('/api/teams/{team_id}/badges/', { params: { path: { team_id: props.team } } })).then((r) => {
    if ('error' in r) return void (loadError.value = r.error)
    const found: Badge | undefined = r.data.find((b) => b.id === props.badge)
    if (!found) return void (loadError.value = t('web.badgeNotFound'))
    draft.value = badgeDraft(found)
    holders.value = found.holders.length
    saved.value = signature(draft.value)
  })
}

const back = () => router.push({ name: 'badges', params: { team: props.team } })

async function save() {
  const d = draft.value!
  if (!d.name.trim()) return void (error.value = t('badges.needsName'))
  busy.value = true
  error.value = null
  const body = badgeBody(d)
  const r = await load(() =>
    d.id === null
      ? api.POST('/api/teams/{team_id}/badges/', { params: { path: { team_id: props.team } }, body })
      : api.PUT('/api/badges/{id}/', { params: { path: { id: d.id } }, body }),
  )
  busy.value = false
  if ('error' in r) return void (error.value = r.error)
  saved.value = signature(d)
  await back()
}

async function remove() {
  const id = draft.value?.id
  if (id == null) return
  const message = holders.value ? t('badges.deleteHolders', { n: holders.value }) : t('badges.deleteMessage')
  if (!(await confirm(t('badges.deleteHeader'), message, t('common.delete'), 'destructive'))) return
  const { response } = await api.DELETE('/api/badges/{id}/', { params: { path: { id } } }).catch(() => ({ response: null }))
  if (!response?.ok) return void (error.value = t('common.nothingDeleted'))
  saved.value = signature(draft.value)
  await back()
}

onBeforeRouteLeave(async () => !dirty.value || (await confirm(t('web.unsavedHeader'), t('web.unsavedBadgeMessage'), t('checklist.discard'), 'destructive')))
const warnOnClose = (e: BeforeUnloadEvent) => {
  if (dirty.value) e.preventDefault()
}
onMounted(() => window.addEventListener('beforeunload', warnOnClose))
onBeforeUnmount(() => window.removeEventListener('beforeunload', warnOnClose))
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'badges', params: { team } }" class="web-muted small web-back">{{ t('web.backToBadges') }}</RouterLink>
    <h1>{{ badge === undefined ? t('badges.newBadge') : (draft?.name || t('badges.title')) }}</h1>
  </header>
  <div v-if="loadError" class="text-danger" role="alert">{{ loadError }}</div>
  <p v-else-if="!draft" class="web-muted">{{ t('common.loading') }}</p>
  <form v-else class="web-badge-form d-flex flex-column gap-3" @submit.prevent="save">
    <BadgeFields v-model="draft" />
    <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
    <div class="d-flex gap-2 web-badge-buttons">
      <IonButton type="submit" :disabled="busy">{{ t('common.save') }}</IonButton>
      <IonButton fill="outline" :disabled="busy" @click="back">{{ t('common.cancel') }}</IonButton>
      <IonButton v-if="draft.id !== null" fill="clear" color="danger" class="ms-auto" :disabled="busy" @click="remove">{{ t('badges.delete') }}</IonButton>
    </div>
  </form>
</template>

<style scoped>
.web-badge-form {
  max-width: 560px;
}
/* main.css stretches buttons in a row (phone); here they keep their width. */
.web-badge-buttons > ion-button {
  flex: none;
}
</style>
