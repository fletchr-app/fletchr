<script setup lang="ts">
import { IonIcon } from '@ionic/vue'
import { checkmark } from 'ionicons/icons'
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import AppPage from '@/components/AppPage.vue'
import ErrorText from '@/components/ErrorText.vue'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { gridOf, isAnswered, progressOf } from '@/lib/checklist'

// A checklist across a course group: one row per archer (their newest list of this template), one column per item, so the
// coaches see at a glance who is where. A tap on a name opens that archer's list. Online.
const route = useRoute()
const { api } = useAuth()
const templateId = Number(route.params.template)

const template = useRemote(async () => (await api.GET('/api/checklist-templates/{id}/', { params: { path: { id: templateId } } })).data ?? null)
const lists = useRemote(async () => (await api.GET('/api/checklists/', { params: { query: { template: templateId } } })).data ?? null)
const rows = computed(() => gridOf(lists.data.value ?? []))
// The columns come from the template as it is now; an item a list does not have shows empty.
const items = computed(() => (template.data.value?.sections ?? []).flatMap((s) => s.items ?? []))
</script>

<template>
  <AppPage :title="template.data.value?.name ?? $t('checklist.grid')">
    <div class="screen">
      <ErrorText :message="template.error.value ?? lists.error.value" />
      <div v-if="lists.loading.value && !lists.data.value">{{ $t('common.loading') }}</div>
      <div v-else-if="rows.length === 0" class="muted">{{ $t('checklist.noneAssigned') }}</div>
      <div v-else class="grid-wrap">
        <table class="grid">
          <thead>
            <tr>
              <th class="name"></th>
              <th v-for="item in items" :key="item.key" class="col"><span>{{ item.title }}</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.list.uid">
              <th class="name">
                <router-link :to="`/checklists/${r.list.uid}`">{{ r.list.archer_name }}</router-link>
                <div class="faint">{{ $t('checklist.progress', progressOf(r.list)) }}</div>
              </th>
              <td v-for="item in items" :key="item.key" class="cell">
                <IonIcon v-if="isAnswered(r.answers.get(item.key))" :icon="checkmark" color="success" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </AppPage>
</template>

<style scoped>
.grid-wrap {
  overflow-x: auto;
}
.grid {
  border-collapse: collapse;
}
.grid th,
.grid td {
  border-bottom: 1px solid color-mix(in srgb, currentcolor 12%, transparent);
  padding: 4px;
}
.name {
  position: sticky;
  left: 0;
  background: var(--ion-background-color);
  text-align: left;
  min-width: 120px;
  font-weight: 600;
}
.col {
  vertical-align: bottom;
}
/* Long titles end in an ellipsis, so the head stays low; the list itself shows them whole. */
.col span {
  display: inline-block;
  max-height: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  writing-mode: vertical-rl;
  transform: rotate(180deg);
  font-weight: 400;
  font-size: 0.8rem;
  white-space: nowrap;
}
.cell {
  text-align: center;
  min-width: 28px;
}
</style>
