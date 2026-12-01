<script setup lang="ts">
import { IonChip, IonIcon, IonItem, IonLabel, IonList } from '@ionic/vue'
import { add } from 'ionicons/icons'
import { computed, ref } from 'vue'

import AddArcher from '@/components/AddArcher.vue'
import AppAvatar from '@/components/AppAvatar.vue'
import BadgeStrip from '@/components/BadgeStrip.vue'

import ErrorText from '@/components/ErrorText.vue'
import { sessionTypeKey } from '@/lib/log-model'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { useScheduleCache } from '@/composables/useScheduleCache'
import type { components } from '@/lib/api-types'

const REFRESH_MS = 10000

const props = defineProps<{ team: components['schemas']['Team'] }>()
const { api } = useAuth()

const addArcher = ref<InstanceType<typeof AddArcher> | null>(null)
const { data, error, reload } = useRemote(
  async () => (await api.GET('/api/teams/{team_id}/overview/', { params: { path: { team_id: props.team.id } } })).data ?? null,
  { pollMs: REFRESH_MS, keepPolling: () => true },
)

// Archers who shot nothing in the last 7 days are marked, and a chip shows only them.
const onlyIdle = ref(false)
const idle = computed(() => (data.value ?? []).filter((a) => a.arrows_7d === 0).length)
const shown = computed(() => (onlyIdle.value ? (data.value ?? []).filter((a) => a.arrows_7d === 0) : (data.value ?? [])))
// Without a connection the archers from the copy of the roster (names only), so a coach at the range still reaches their
// profiles and checklists.
const cache = useScheduleCache()
const saved = computed(() => (data.value ? [] : (cache.state.value.rosters[String(props.team.id)] ?? []).filter((m) => m.role === 'archer')))
</script>

<template>
  <div class="d-flex flex-column gap-2">
    <div class="d-flex align-items-center justify-content-between">
      <h2 class="h5 m-0">{{ $t('teams.archersTitle') }}</h2>
      <button type="button" class="section-icon" :aria-label="$t('teams.addArcher')" @click="addArcher?.ask()"><IonIcon :icon="add" /></button>
    </div>
    <AddArcher ref="addArcher" :team-id="team.id" @added="reload" />
    <ErrorText v-if="!saved.length" :message="error" />
    <IonList v-if="saved.length" inset>
      <IonItem v-for="m in saved" :key="m.user_id" :router-link="`/archers/${m.user_id}?name=${encodeURIComponent(m.name)}`" detail lines="full">
        <AppAvatar slot="start" :name="m.name" />
        <IonLabel class="ion-text-wrap">{{ m.name }}</IonLabel>
      </IonItem>
    </IonList>
    <div v-if="data?.length === 0">{{ $t('teams.noArchers') }}</div>
    <div v-if="idle > 0 || onlyIdle" class="d-flex">
      <IonChip class="m-0 chip" :outline="!onlyIdle" :class="{ selected: onlyIdle }" @click="onlyIdle = !onlyIdle">{{ $t('teams.notTrained', { n: idle }) }}</IonChip>
    </div>
    <IonList v-if="shown.length" inset>
      <IonItem
        v-for="archer in shown"
        :key="archer.user_id"
        :router-link="`/archers/${archer.user_id}?name=${encodeURIComponent(archer.name)}`"
        detail
        lines="full"
      >
        <AppAvatar slot="start" :name="archer.name" :url="archer.avatar_url" />
        <IonLabel class="ion-text-wrap">
          <h3>{{ archer.name }}{{ archer.role !== 'archer' ? ` (${$t('teams.coachSuffix')})` : '' }}{{ archer.managed ? ` (${$t('teams.noAccount')})` : '' }}{{ archer.last_session?.live ? `  ● ${$t('teams.shootingNow')}` : '' }}<BadgeStrip :badges="archer.badges" /></h3>
          <p>
            {{ archer.last_session ? $t('teams.lastSession', { date: new Date(archer.last_session.started_at).toLocaleDateString(), type: $t(sessionTypeKey(archer.last_session.type)) }) : $t('teams.noSessions') }} ·
            {{ $t('teams.arrows7d', { n: archer.arrows_7d }, archer.arrows_7d) }}{{ archer.arrows_7d === 0 ? ` · ${$t('teams.idleMark')}` : '' }}
          </p>
        </IonLabel>
      </IonItem>
    </IonList>
  </div>
</template>

<style scoped>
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
