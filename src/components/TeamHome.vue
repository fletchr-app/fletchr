<script setup lang="ts">
import { IonItem, IonLabel, IonList, IonNote } from '@ionic/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import AppAvatar from '@/components/AppAvatar.vue'
import ErrorText from '@/components/ErrorText.vue'
import SectionLink from '@/components/SectionLink.vue'
import TeamOverview from '@/components/TeamOverview.vue'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import type { components } from '@/lib/api-types'
import { itemCount } from '@/lib/checklist'
import { eventTitle } from '@/lib/schedule'

// A team as its coaches see it, on one page like a profile: the archers, the next trainings, the checklists, the evaluation
// forms and the members, each with a plus for a new one and an arrow to the rest. The editors stay screens of their own.
const props = defineProps<{ team: components['schemas']['Team'] }>()
const { t, locale } = useI18n()
const { api } = useAuth()
const DAY_MS = 86_400_000
const NEXT = 3
const base = computed(() => `/team/${props.team.id}`)
const path = { params: { path: { team_id: props.team.id } } }

const dates = useRemote(async () => {
  const query = { team: props.team.id, from: new Date().toISOString(), to: new Date(Date.now() + 28 * DAY_MS).toISOString() }
  return (await api.GET('/api/events/agenda/', { params: { query } })).data ?? null
})
const next = computed(() => (dates.data.value ?? []).filter((e) => !e.cancelled).slice(0, NEXT))
const checklists = useRemote(async () => (await api.GET('/api/teams/{team_id}/checklist-templates/', path)).data ?? null)
const forms = useRemote(async () => (await api.GET('/api/teams/{team_id}/evaluation-templates/', path)).data ?? null)
const members = useRemote(async () => (await api.GET('/api/teams/{team_id}/members/', path)).data ?? null)
// The archers are in their own section above; here the coaches and admins, and the way to the members page.
const staff = computed(() => (members.data.value ?? []).filter((m) => m.role !== 'archer'))

type Item = components['schemas']['AgendaItem']
const title = (e: Item) => {
  const text = eventTitle(e)
  return text.startsWith('event.kind.') ? t(text) : text
}
const when = (iso: string) => new Date(iso).toLocaleString(locale.value, { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
</script>

<template>
  <div class="d-flex flex-column gap-3">
    <TeamOverview :team="team" />

    <section class="d-flex flex-column gap-2">
      <div class="d-flex align-items-center justify-content-between">
        <h2 class="h5 m-0">{{ $t('teams.nextDates') }}</h2>
        <SectionLink :to="`${base}/agenda`" />
      </div>
      <ErrorText :message="dates.error.value" />
      <IonList v-if="next.length" inset class="m-0">
        <IonItem v-for="e in next" :key="e.id" :router-link="`${base}/agenda`" detail lines="full">
          <IonLabel class="ion-text-wrap">
            {{ title(e) }}
            <p>{{ when(e.start) }}{{ e.location ? ` · ${e.location}` : '' }}</p>
          </IonLabel>
        </IonItem>
      </IonList>
      <div v-else-if="dates.data.value" class="muted">{{ $t('teams.noDates') }}</div>
    </section>

    <section class="d-flex flex-column gap-2">
      <div class="d-flex align-items-center justify-content-between">
        <h2 class="h5 m-0">{{ $t('checklist.templatesTitle') }}</h2>
        <SectionLink :add="`${base}/checklists?new=1`" :add-label="$t('checklist.newTemplate')" :to="`${base}/checklists`" />
      </div>
      <ErrorText :message="checklists.error.value" />
      <IonList v-if="checklists.data.value?.length" inset class="m-0">
        <IonItem v-for="c in checklists.data.value" :key="c.id" :router-link="`${base}/checklists/${c.id}/grid`" detail lines="full">
          <IonLabel class="ion-text-wrap">{{ c.name }}</IonLabel>
          <IonNote slot="end">{{ $t('checklist.items', { n: itemCount(c.sections) }) }}</IonNote>
        </IonItem>
      </IonList>
      <div v-else-if="checklists.data.value" class="muted">{{ $t('checklist.noTemplates') }}</div>
    </section>

    <section class="d-flex flex-column gap-2">
      <div class="d-flex align-items-center justify-content-between">
        <h2 class="h5 m-0">{{ $t('evaluations.formsTitle') }}</h2>
        <SectionLink :to="`${base}/forms`" />
      </div>
      <ErrorText :message="forms.error.value" />
      <IonList v-if="forms.data.value?.length" inset class="m-0">
        <IonItem v-for="f in forms.data.value" :key="f.id" :router-link="`${base}/forms`" detail lines="full">
          <IonLabel class="ion-text-wrap">{{ f.name }}</IonLabel>
        </IonItem>
        <IonItem :router-link="`${base}/progress`" detail lines="full">
          <IonLabel>{{ $t('progress.teamTitle') }}</IonLabel>
        </IonItem>
      </IonList>
    </section>

    <section class="d-flex flex-column gap-2">
      <div class="d-flex align-items-center justify-content-between">
        <h2 class="h5 m-0">{{ $t('teams.staffTitle') }}</h2>
        <SectionLink :to="base" />
      </div>
      <ErrorText :message="members.error.value" />
      <IonList inset class="m-0">
        <IonItem v-for="m in staff" :key="m.user_id" lines="full">
          <AppAvatar slot="start" :name="m.name || m.email" :url="m.avatar_url" />
          <IonLabel class="ion-text-wrap">{{ m.name || m.email }}</IonLabel>
          <IonNote slot="end">{{ $t(`roles.${m.role}`) }}</IonNote>
        </IonItem>
        <IonItem :router-link="base" detail lines="full">
          <IonLabel class="ion-text-wrap">{{ team.my_role === 'admin' ? $t('teams.manage') : $t('teams.membersEdit') }}</IonLabel>
        </IonItem>
        <IonItem v-if="team.show_ranking" :router-link="`${base}/ranking`" detail lines="full">
          <IonLabel>{{ $t('ranking.title') }}</IonLabel>
        </IonItem>
      </IonList>
    </section>
  </div>
</template>
