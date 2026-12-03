<script setup lang="ts">
import { computed } from 'vue'

import HomeworkRow from '@/components/HomeworkRow.vue'
import SectionLink from '@/components/SectionLink.vue'
import { useHomework, useToday } from '@/composables/useHomework'
import { stateOf } from '@/lib/homework'

// The open homework of an archer on their profile, for themselves and their coaches, who give more from here.
const props = defineProps<{ archer: number; archerName: string; canGive: boolean }>()
const homework = useHomework()
const today = useToday()
void homework.refreshArcher(props.archer)
const rows = computed(() => homework.all.value.filter((h) => h.archer === props.archer))
const open = computed(() => rows.value.filter((h) => ['open', 'overdue'].includes(stateOf(h, today.value))))
const add = computed(() => (props.canGive ? { path: '/homework/new', query: { archer: props.archer, name: props.archerName } } : undefined))
</script>

<template>
  <div v-if="canGive || rows.length" class="d-flex flex-column gap-2">
    <div class="d-flex align-items-center justify-content-between">
      <h2 class="h5 m-0">{{ $t('homework.title') }}</h2>
      <SectionLink :add="add" :add-label="$t('homework.new')" :to="rows.length ? `/archers/${archer}/homework` : undefined" />
    </div>
    <div v-if="open.length"><HomeworkRow v-for="h in open" :key="h.uid" :homework="h" :today="today" /></div>
    <div v-else class="muted">{{ $t(rows.length ? 'homework.noneOpen' : 'homework.none') }}</div>
  </div>
</template>
