<script setup lang="ts">
import { onIonViewWillEnter } from '@ionic/vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import AppPage from '@/components/AppPage.vue'
import HomeworkRow from '@/components/HomeworkRow.vue'
import { useHomework, useToday } from '@/composables/useHomework'
import { stateOf } from '@/lib/homework'

// All homework of an archer: what is open, then what was done or has ended.
const id = Number(useRoute().params.id)
const homework = useHomework()
const today = useToday()
onIonViewWillEnter(() => void homework.refreshArcher(id))
const rows = computed(() => homework.all.value.filter((h) => h.archer === id))
const isOpen = (state: string) => state === 'open' || state === 'overdue'
const sections = computed(() =>
  [
    { title: 'homework.open', rows: rows.value.filter((h) => isOpen(stateOf(h, today.value))) },
    { title: 'homework.finished', rows: rows.value.filter((h) => !isOpen(stateOf(h, today.value))) },
  ].filter((s) => s.rows.length),
)
</script>

<template>
  <AppPage :title="$t('homework.title')">
    <div class="screen">
      <div v-if="homework.offline.value" class="muted">{{ $t('homework.fromPhone') }}</div>
      <div v-if="rows.length === 0" class="muted">{{ $t('homework.none') }}</div>
      <section v-for="s in sections" :key="s.title">
        <h2 class="h5 m-0">{{ $t(s.title) }}</h2>
        <HomeworkRow v-for="h in s.rows" :key="h.uid" :homework="h" :today="today" />
      </section>
    </div>
  </AppPage>
</template>
