<script setup lang="ts">
import { computed } from 'vue'

import HomeworkRow from '@/components/HomeworkRow.vue'
import SectionLink from '@/components/SectionLink.vue'
import { useAuth } from '@/composables/useAuth'
import { useHomework, useToday } from '@/composables/useHomework'
import { forToday } from '@/lib/homework'

// Your open homework above the feed, soonest first; not there when nothing is open.
const SHOWN = 3
const { userId } = useAuth()
const { mine } = useHomework()
const today = useToday()
const open = computed(() => forToday(mine.value, today.value).slice(0, SHOWN))
</script>

<template>
  <section v-if="open.length" class="homework-today">
    <div class="d-flex align-items-center justify-content-between">
      <h2 class="h5 m-0">{{ $t('homework.title') }}</h2>
      <SectionLink :to="`/archers/${userId}/homework`" />
    </div>
    <HomeworkRow v-for="h in open" :key="h.uid" :homework="h" :today="today" />
  </section>
</template>

<style scoped>
.homework-today {
  padding: 12px;
  border: 1px solid var(--chart-border);
  border-radius: 12px;
}
</style>
