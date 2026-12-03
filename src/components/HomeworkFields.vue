<script setup lang="ts">
import FormField from '@/components/FormField.vue'

// What can also be changed after homework was given; the slot is for how often, above the last day.
defineProps<{ repeating: boolean }>()
const model = defineModel<{ title: string; description: string; link: string; due_on: string }>({ required: true })
</script>

<template>
  <FormField v-model="model.title" :label="$t('homework.fieldTitle')" capitalize="sentences" />
  <FormField v-model="model.description" :label="$t('homework.description')" capitalize="sentences" multiline />
  <FormField v-model="model.link" :label="$t('homework.linkField')" inputmode="url" />
  <slot />
  <FormField v-model="model.due_on" type="date" :label="$t(repeating ? 'homework.lastDay' : 'homework.due')" />
</template>
