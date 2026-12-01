<script setup lang="ts">
import { IonChip, onIonViewWillEnter } from '@ionic/vue'
import { computed, ref } from 'vue'

import AppPage from '@/components/AppPage.vue'
import AppButton from '@/components/AppButton.vue'
import TeamHome from '@/components/TeamHome.vue'
import TeamRoster from '@/components/TeamRoster.vue'
import { useTeams } from '@/composables/useTeams'
import { localStore } from '@/lib/local-store'

// The Team tab: one team at a time. With several, chips at the top pick one, and the choice is kept on this phone. A coach sees
// the team's page (TeamHome), an archer the schedule and the members.
const KEY = 'team:selected'
const { teams, loaded, load } = useTeams()
const chosen = ref<number | null>(null)
void localStore.get(KEY).then((saved) => {
  if (saved && chosen.value === null) chosen.value = Number(saved)
})
const team = computed(() => teams.value.find((t) => t.id === chosen.value) ?? teams.value[0] ?? null)
function pick(id: number) {
  chosen.value = id
  void localStore.set(KEY, String(id))
}

// Back from an editor (a new badge, checklist or form): the team's page reads its sections again.
const home = ref<InstanceType<typeof TeamHome> | null>(null)
onIonViewWillEnter(() => {
  void load(false)
  home.value?.reload()
})
</script>

<template>
  <AppPage :title="team?.name ?? $t('team.title')" :back="false">
    <div class="screen">
      <div v-if="loaded && teams.length === 0" class="d-flex flex-column gap-2">
        <div>{{ $t('team.noTeam') }}</div>
        <AppButton secondary router-link="/join-team">{{ $t('team.joinTeam') }}</AppButton>
      </div>
      <div v-if="teams.length > 1" class="d-flex flex-wrap gap-1">
        <IonChip v-for="t in teams" :key="t.id" class="m-0" :outline="t.id !== team?.id" :class="{ selected: t.id === team?.id }" @click="pick(t.id)">{{ t.name }}</IonChip>
      </div>
      <template v-if="team">
        <TeamHome v-if="team.my_role !== 'archer'" ref="home" :key="team.id" :team="team" />
        <div v-else class="d-flex flex-column gap-2">
          <AppButton secondary :router-link="`/team/${team.id}/agenda`">{{ $t('schedule.agenda') }}</AppButton>
          <TeamRoster :key="team.id" :team-id="team.id" />
        </div>
      </template>
    </div>
  </AppPage>
</template>
