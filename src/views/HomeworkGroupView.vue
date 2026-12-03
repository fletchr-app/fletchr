<script setup lang="ts">
import { onIonViewWillEnter } from '@ionic/vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import AppPage from '@/components/AppPage.vue'
import HomeworkManage from '@/components/HomeworkManage.vue'
import HomeworkRow from '@/components/HomeworkRow.vue'
import HomeworkWhat from '@/components/HomeworkWhat.vue'
import { useHomework, useToday } from '@/composables/useHomework'

// Homework given to several archers at once, for the coach: who has done it.
const group = useRoute().params.group as string
const homework = useHomework()
const today = useToday()
onIonViewWillEnter(() => void homework.pull())
const rows = computed(() => homework.all.value.filter((h) => h.group === group && homework.coaches(h)).sort((a, b) => a.archer_name.localeCompare(b.archer_name)))
</script>

<template>
  <AppPage :title="$t('homework.title')">
    <div class="screen">
      <div v-if="homework.offline.value" class="muted">{{ $t('homework.fromPhone') }}</div>
      <div v-if="!rows.length" class="muted">{{ $t('homework.notFound') }}</div>
      <template v-else>
        <HomeworkWhat :homework="rows[0]!" />
        <div><HomeworkRow v-for="h in rows" :key="h.uid" :homework="h" :today="today" by-name /></div>
        <HomeworkManage :rows="rows" group />
      </template>
    </div>
  </AppPage>
</template>
