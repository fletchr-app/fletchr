<script setup lang="ts">
import { IonButton, IonCheckbox, IonItem, IonList } from '@ionic/vue'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'

import ClubPicker from '@/components/ClubPicker.vue'
import type { components } from '@/lib/api-types'
import type { ApiClient } from '@/lib/auth-session'
import { clubApi, clubLabel, type Club } from '@/lib/clubs'

type Holder = components['schemas']['ClubHolder']

// The team's club (#229), set by an admin. The first club gives every archer a row with it. A change asks which archers
// still in the old club move along (all ticked); they are notified. Taking the club away changes no row.
// The API comes in as a prop: the app and the browser have their own client.
const props = defineProps<{ teamId: number; club: Club | null; api: ApiClient }>()
const emit = defineEmits<{ changed: [] }>()
const { t, locale } = useI18n()
const clubs = clubApi(props.api)

const picking = ref(false)
const busy = ref(false)
const error = ref<string | null>(null)
// A change waiting for the answer: the new club, the archers with the old one, and who is ticked.
const pending = ref<{ club: Club; holders: Holder[]; move: Set<number> } | null>(null)

async function send(clubId: number | null, move: number[] = []): Promise<boolean> {
  busy.value = true
  error.value = null
  try {
    const { data } = await props.api.PATCH('/api/teams/{team_id}/', { params: { path: { team_id: props.teamId } }, body: { club_id: clubId, move } })
    if (!data) throw new Error('refused')
    emit('changed')
    return true
  } catch {
    error.value = t('teamClub.failed')
    return false
  } finally {
    busy.value = false
  }
}

async function picked(club: Club) {
  picking.value = false
  if (club.id === props.club?.id) return
  if (!props.club) return void (await send(club.id))
  busy.value = true
  const holders = await props.api
    .GET('/api/teams/{team_id}/club-holders/', { params: { path: { team_id: props.teamId } } })
    .then((r) => r.data ?? null)
    .catch(() => null)
  busy.value = false
  if (holders === null) return void (error.value = t('teamClub.failed'))
  if (!holders.length) return void (await send(club.id))
  pending.value = { club, holders, move: new Set(holders.map((h) => h.id)) }
}

function toggle(id: number, on: boolean) {
  const move = pending.value?.move
  if (!move) return
  if (on) move.add(id)
  else move.delete(id)
}

async function confirmChange() {
  const p = pending.value
  if (p && (await send(p.club.id, [...p.move]))) pending.value = null
}
</script>

<template>
  <div class="d-flex flex-column gap-2">
    <div class="fw-semibold">{{ $t('teamClub.title') }}</div>
    <div>{{ club ? clubLabel(club, locale) : $t('teamClub.none') }}</div>
    <div class="faint">{{ $t('teamClub.hint') }}</div>

    <div v-if="pending" class="d-flex flex-column gap-2">
      <div>{{ $t('teamClub.question', { n: pending.holders.length, club: club?.name ?? '', next: pending.club.name }) }}</div>
      <IonList class="m-0">
        <IonItem v-for="h in pending.holders" :key="h.id">
          <IonCheckbox :checked="pending.move.has(h.id)" justify="start" label-placement="end" @ion-change="toggle(h.id, $event.detail.checked)">{{ h.name }}</IonCheckbox>
        </IonItem>
      </IonList>
      <div class="faint">{{ $t('teamClub.questionHint') }}</div>
      <div class="d-flex gap-2 flex-wrap">
        <IonButton class="m-0" :disabled="busy" @click="confirmChange">{{ $t('teamClub.change', { n: pending.move.size }) }}</IonButton>
        <IonButton fill="clear" class="m-0" :disabled="busy" @click="pending = null">{{ $t('common.cancel') }}</IonButton>
      </div>
    </div>
    <div v-else class="d-flex gap-2 flex-wrap">
      <IonButton fill="outline" class="m-0" :disabled="busy" @click="picking = true">{{ club ? $t('teamClub.changeClub') : $t('teamClub.choose') }}</IonButton>
      <IonButton v-if="club" fill="clear" class="m-0" :disabled="busy" @click="send(null)">{{ $t('teamClub.remove') }}</IonButton>
    </div>
    <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
    <ClubPicker :open="picking" :clubs="clubs" @close="picking = false" @pick="picked" />
  </div>
</template>
