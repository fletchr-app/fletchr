<script setup lang="ts">
import { IonIcon } from '@ionic/vue'
import { checkmark } from 'ionicons/icons'
import { computed } from 'vue'

import { type ChecklistSection, type gridOf, isAnswered, progressOf, sectionSpans } from '@/lib/checklist'

// A checklist across a course group, shared by the phone and the browser: one row per archer, one column per item of the
// template as it is now (an item a list does not have shows empty). The phone shows ticks only; the browser (`detailed`)
// groups the columns by section, shows answers as text and keeps the head in view. The name cell is a slot (the phone links it).
// Read only, no API call.
type Row = ReturnType<typeof gridOf>[number]
const props = defineProps<{ sections: ChecklistSection[]; rows: Row[]; detailed?: boolean }>()
defineSlots<{ name(props: { row: Row }): unknown }>()

const items = computed(() => props.sections.flatMap((s) => s.items ?? []))
const spans = computed(() => sectionSpans(props.sections))
</script>

<template>
  <div class="grid-wrap" :class="{ detailed }">
    <table class="grid">
      <thead>
        <tr v-if="detailed">
          <th class="name"></th>
          <th v-for="s in spans" :key="s.key" :colspan="s.span" class="section-head">{{ s.title }}</th>
        </tr>
        <tr>
          <th class="name"></th>
          <th v-for="item in items" :key="item.key" class="col" :title="item.title"><span>{{ item.title }}</span></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="r in rows" :key="r.list.uid">
          <th class="name">
            <slot name="name" :row="r">{{ r.list.archer_name }}</slot>
            <div class="faint">{{ $t('checklist.progress', progressOf(r.list)) }}</div>
          </th>
          <td v-for="item in items" :key="item.key" class="cell">
            <template v-if="detailed && r.answers.get(item.key)?.value">
              <span class="answer" :title="r.answers.get(item.key)!.value">{{ r.answers.get(item.key)!.value }}</span>
            </template>
            <IonIcon v-else-if="isAnswered(r.answers.get(item.key))" :icon="checkmark" color="success" :aria-label="$t('checklist.ticked')" />
            <span v-else-if="detailed" class="open" :aria-label="$t('checklist.open')">·</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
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

/* Browser: the table scrolls in its own box, so the head and the names stay in view both ways. */
.detailed {
  max-height: calc(100vh - 160px);
  overflow: auto;
}
.detailed thead th {
  position: sticky;
  top: 0;
  background: var(--ion-background-color);
  z-index: 1;
}
.detailed thead tr:nth-child(2) th {
  top: 2rem;
}
.detailed thead .name {
  z-index: 2;
}
.detailed .name {
  min-width: 180px;
}
.section-head {
  height: 2rem;
  font-size: 0.8rem;
  font-weight: 600;
  text-align: left;
  white-space: nowrap;
  border-left: 1px solid color-mix(in srgb, currentcolor 20%, transparent);
}
.answer {
  display: inline-block;
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.8rem;
}
.open {
  color: var(--ion-color-medium);
}
</style>
