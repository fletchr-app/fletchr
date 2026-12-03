<script setup lang="ts">
import { alertController, IonButton } from '@ionic/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, RouterView, useRouter } from 'vue-router'

import { useWebAuth } from './useWebAuth'

// The frame of every page: teams you coach and their areas on the left, the page on the right.
const { t } = useI18n()
const router = useRouter()
const { me, coachedTeams, signOut } = useWebAuth()
const name = computed(() => me.value?.profile.name || me.value?.email || '')

async function askSignOut() {
  const alert = await alertController.create({
    header: t('web.signOut'),
    message: t('web.signOutMessage'),
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      { text: t('web.signOut'), role: 'confirm' },
    ],
  })
  await alert.present()
  const { role } = await alert.onDidDismiss()
  if (role !== 'confirm') return
  await signOut()
  await router.replace({ name: 'sign-in' })
}
</script>

<template>
  <div class="web-narrow">{{ t('web.narrow') }}</div>
  <div class="web-shell">
    <nav class="web-side" :aria-label="t('web.teams')">
      <div class="web-brand">Fletchr</div>
      <template v-if="coachedTeams?.length">
        <section v-for="team in coachedTeams" :key="team.id" class="web-team">
          <div class="web-team-name">{{ team.name }}</div>
          <RouterLink :to="{ name: 'schedule', params: { team: team.id } }" class="web-link">{{ t('schedule.agenda') }}</RouterLink>
          <RouterLink :to="{ name: 'checklists', params: { team: team.id } }" class="web-link">{{ t('web.checklists') }}</RouterLink>
          <RouterLink :to="{ name: 'homework', params: { team: team.id } }" class="web-link">{{ t('homework.title') }}</RouterLink>
          <RouterLink :to="{ name: 'evaluations', params: { team: team.id } }" class="web-link">{{ t('web.evaluations') }}</RouterLink>
          <RouterLink :to="{ name: 'notes', params: { team: team.id } }" class="web-link">{{ t('notes.coachNotes') }}</RouterLink>
          <RouterLink :to="{ name: 'badges', params: { team: team.id } }" class="web-link">{{ t('web.badges') }}</RouterLink>
          <RouterLink :to="{ name: 'team-stats', params: { team: team.id } }" class="web-link">{{ t('webStats.title') }}</RouterLink>
          <RouterLink :to="{ name: 'members', params: { team: team.id } }" class="web-link">{{ t('teams.members') }}</RouterLink>
        </section>
      </template>
      <div class="web-side-foot">
        <div class="small text-truncate" :title="name">{{ name }}</div>
        <IonButton size="small" fill="outline" @click="askSignOut">{{ t('web.signOut') }}</IonButton>
      </div>
    </nav>
    <main class="web-main">
      <p v-if="coachedTeams === null" class="web-muted">{{ t('common.couldNotLoad') }}</p>
      <p v-else-if="coachedTeams.length === 0" class="web-muted">{{ t('web.noTeams') }}</p>
      <RouterView v-else />
    </main>
  </div>
</template>
