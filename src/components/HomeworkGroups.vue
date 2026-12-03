<script setup lang="ts">
import { IonItem, IonLabel, IonList, IonNote } from '@ionic/vue'
import { computed } from 'vue'

import { useHomework, useToday } from '@/composables/useHomework'
import { useHomeworkText } from '@/composables/useHomeworkText'
import { byGroup, isUpToDate } from '@/lib/homework'

// What was given in a team, newest first, with how many archers are up to date.
const props = defineProps<{ team: number; limit?: number }>()
const homework = useHomework()
const today = useToday()
const { until } = useHomeworkText()
const groups = computed(() => byGroup(homework.all.value.filter((h) => h.team === props.team && homework.coaches(h))).slice(0, props.limit))
const done = (rows: (typeof groups.value)[number]) => rows.filter((h) => isUpToDate(h, today.value)).length
</script>

<template>
  <IonList v-if="groups.length" inset class="m-0">
    <IonItem v-for="g in groups" :key="g[0]!.group" :router-link="`/homework/groups/${g[0]!.group}`" detail lines="full">
      <IonLabel class="ion-text-wrap">
        {{ g[0]!.title }}
        <p>{{ g.length === 1 ? `${g[0]!.archer_name} · ` : '' }}{{ until(g[0]!) }}</p>
      </IonLabel>
      <IonNote slot="end">{{ $t('homework.upToDate', { done: done(g), n: g.length }) }}</IonNote>
    </IonItem>
  </IonList>
  <div v-else class="muted">{{ $t('homework.none') }}</div>
</template>
