<script setup lang="ts">
import { useHomeworkText } from '@/composables/useHomeworkText'
import type { Homework } from '@/lib/homework'

// What is to be done: title, text, link, how often and until when.
defineProps<{ homework: Homework }>()
const { day, until } = useHomeworkText()
</script>

<template>
  <div class="d-flex flex-column gap-2">
    <h2 class="h4 m-0">{{ homework.title }}</h2>
    <div class="muted">
      <template v-if="homework.per_week">{{ $t('homework.perWeek', homework.per_week) }} · </template>{{ until(homework) }}
    </div>
    <div v-if="homework.description" class="text-pre">{{ homework.description }}</div>
    <a v-if="homework.link" :href="homework.link" target="_blank" rel="noopener" class="text-break">{{ homework.link }}</a>
    <div v-if="homework.created_by_name" class="faint">{{ $t('homework.givenBy', { name: homework.created_by_name, date: day(homework.starts_on) }) }}</div>
  </div>
</template>
