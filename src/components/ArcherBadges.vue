<script setup lang="ts">
import { actionSheetController, alertController, IonIcon } from '@ionic/vue'
import { add as addIcon } from 'ionicons/icons'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'

import BadgeIcon from '@/components/BadgeIcon.vue'
import ErrorText from '@/components/ErrorText.vue'
import { useAuth } from '@/composables/useAuth'
import { awardable, type Badge, type HeldBadge } from '@/lib/badges'
import { errorMessage } from '@/lib/errors'

// The badges of an archer on their profile (specs/design/checklists-and-badges.md, #194). Everyone who opens the profile sees
// them; a tap shows what it is, from which team and coach. Their coaches award one of the badges of the teams in which they
// coach the archer, and take one back from the same tap. Online only.
const props = defineProps<{ archer: number; badges: HeldBadge[]; canAward: boolean }>()
const emit = defineEmits<{ changed: [] }>()
const { t, locale } = useI18n()
const { api } = useAuth()
const error = ref<string | null>(null)

/** The badges you may award to this archer, from the server; null when it cannot be reached. */
async function mine(): Promise<Badge[] | null> {
  try {
    const r = await api.GET('/api/people/{user_id}/awardable-badges/', { params: { path: { user_id: props.archer } } })
    if (r.data) return r.data
    error.value = errorMessage(r.error)
  } catch {
    error.value = t('common.serverNotReachable')
  }
  return null
}

async function change(run: () => Promise<{ response: Response; error?: unknown }>) {
  try {
    const { response, error: e } = await run()
    if (!response.ok) error.value = errorMessage(e)
  } catch {
    error.value = t('common.serverNotReachable')
  }
  emit('changed')
}

async function award() {
  error.value = null
  const all = await mine()
  if (!all) return
  const choices = awardable(all, props.archer)
  if (choices.length === 0) return void (error.value = all.length ? t('badges.allAwarded') : t('badges.noneToAward'))
  const sheet = await actionSheetController.create({
    header: t('badges.award'),
    buttons: [
      ...choices.map((b) => ({ text: b.name, handler: () => void change(() => api.PUT('/api/badges/{id}/awards/{user_id}/', { params: { path: { id: b.id, user_id: props.archer } } })) })),
      { text: t('common.cancel'), role: 'cancel' },
    ],
  })
  await sheet.present()
}

async function show(b: HeldBadge) {
  error.value = null
  const when = new Date(b.awarded_at).toLocaleDateString(locale.value)
  const lines = [b.description, t('badges.awardedBy', { team: b.team_name, name: b.awarded_by_name || t('badges.formerCoach'), date: when })].filter(Boolean)
  // A coach may take back a badge of a team in which they coach the archer.
  const takeBack = props.canAward ? (await mine())?.some((m) => m.id === b.id) : false
  const alert = await alertController.create({
    header: b.name,
    cssClass: 'pre-line-alert',
    message: lines.join('\n\n'),
    buttons: [
      ...(takeBack
        ? [{ text: t('badges.takeBack'), role: 'destructive', handler: () => void change(() => api.DELETE('/api/badges/{id}/awards/{user_id}/', { params: { path: { id: b.id, user_id: props.archer } } })) }]
        : []),
      { text: t('common.close'), role: 'cancel' },
    ],
  })
  await alert.present()
}
</script>

<template>
  <div v-if="canAward || badges.length" class="d-flex flex-column gap-2">
    <div class="d-flex align-items-center justify-content-between">
      <h2 class="h5 m-0">{{ $t('badges.title') }}</h2>
      <button v-if="canAward" type="button" class="section-icon" :aria-label="$t('badges.award')" @click="award"><IonIcon :icon="addIcon" /></button>
    </div>
    <ErrorText :message="error" />
    <div v-if="badges.length" class="d-flex flex-wrap gap-2">
      <button v-for="b in badges" :key="b.id" type="button" class="held" @click="show(b)">
        <BadgeIcon :icon="b.icon" :color="b.color" :name="b.name" :size="28" />
        <span>{{ b.name }}</span>
      </button>
    </div>
    <div v-else class="muted">{{ $t('badges.none') }}</div>
  </div>
</template>

<style scoped>
.held {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 12px 4px 4px;
  border: 1px solid var(--chart-border);
  border-radius: 999px;
  background: none;
  color: inherit;
}
.section-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 32px;
  margin-right: -6px;
  font-size: 22px;
  color: var(--ion-color-primary);
  background: none;
  border: none;
}
</style>
