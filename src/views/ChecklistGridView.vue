<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import AppPage from '@/components/AppPage.vue'
import ChecklistGrid from '@/components/ChecklistGrid.vue'
import ErrorText from '@/components/ErrorText.vue'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { gridOf } from '@/lib/checklist'

// A checklist across a course group: one row per archer (their newest list of this template), one column per item, so the
// coaches see at a glance who is where. A tap on a name opens that archer's list. Online. The table is shared with the browser.
const route = useRoute()
const { api } = useAuth()
const templateId = Number(route.params.template)

const template = useRemote(async () => (await api.GET('/api/checklist-templates/{id}/', { params: { path: { id: templateId } } })).data ?? null)
const lists = useRemote(async () => (await api.GET('/api/checklists/', { params: { query: { template: templateId } } })).data ?? null)
const rows = computed(() => gridOf(lists.data.value ?? []))
</script>

<template>
  <AppPage :title="template.data.value?.name ?? $t('checklist.grid')">
    <div class="screen">
      <ErrorText :message="template.error.value ?? lists.error.value" />
      <div v-if="lists.loading.value && !lists.data.value">{{ $t('common.loading') }}</div>
      <div v-else-if="rows.length === 0" class="muted">{{ $t('checklist.noneAssigned') }}</div>
      <ChecklistGrid v-else :sections="template.data.value?.sections ?? []" :rows="rows">
        <template #name="{ row }">
          <router-link :to="`/checklists/${row.list.uid}`">{{ row.list.archer_name }}</router-link>
        </template>
      </ChecklistGrid>
    </div>
  </AppPage>
</template>
