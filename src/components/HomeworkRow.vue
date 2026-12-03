<script setup lang="ts">
import { IonIcon } from '@ionic/vue'
import { checkmarkCircle, chevronForward, ellipseOutline } from 'ionicons/icons'
import { computed } from 'vue'

import { useHomework } from '@/composables/useHomework'
import { useHomeworkText } from '@/composables/useHomeworkText'
import { isTicked, isUpToDate, stateOf } from '@/lib/homework'
import type { ShownHomework } from '@/lib/homework-store'

// One archer's homework in a list: a tap on the circle ticks it for today (or takes that back), a tap on the text opens it. For
// whoever only reads it (and in a list by name) the circle says whether it is done, for repeating homework: for this week.
const props = defineProps<{ homework: ShownHomework; today: string; /** The archer's name instead of the title, where the title is above the list. */ byName?: boolean }>()
const store = useHomework()
const { status, line } = useHomeworkText()
const state = computed(() => stateOf(props.homework, props.today))
// Done on an earlier day, or over: changed on its own page only.
const canTick = computed(() => !props.byName && store.canTick(props.homework) && state.value !== 'ended' && (state.value !== 'done' || isTicked(props.homework, props.today)))
const ticked = computed(() => (canTick.value ? isTicked(props.homework, props.today) : isUpToDate(props.homework, props.today)))
const label = computed(() => (canTick.value ? (ticked.value ? 'homework.untick' : 'homework.tick') : ticked.value ? 'homework.markDone' : 'homework.open'))
</script>

<template>
  <div class="homework-row">
    <button type="button" class="tick" :disabled="!canTick" :aria-label="$t(label)" :aria-pressed="ticked" @click="store.tick(homework.uid, today, !ticked)">
      <IonIcon :icon="ticked ? checkmarkCircle : ellipseOutline" :color="ticked ? 'success' : 'medium'" />
    </button>
    <router-link :to="`/homework/${homework.uid}`" class="text">
      <span class="flex-grow-1 min-w-0">
        <span class="d-block">{{ byName ? homework.archer_name : homework.title }}</span>
        <span class="d-block" :class="state === 'overdue' ? 'text-danger' : 'faint'">{{ byName ? status(homework, today) || $t('homework.open') : line(homework, today) }}<template v-if="homework.waiting"> · {{ $t('homework.notSent') }}</template></span>
      </span>
      <IonIcon :icon="chevronForward" class="faint flex-none" />
    </router-link>
  </div>
</template>

<style scoped>
.homework-row {
  display: flex;
  align-items: stretch;
  border-bottom: 1px solid color-mix(in srgb, currentcolor 12%, transparent);
}
.homework-row:last-child {
  border-bottom: none;
}
.tick {
  display: flex;
  align-items: center;
  flex: none;
  padding: 10px 12px 10px 4px;
  font-size: 1.75rem;
  background: none;
  border: none;
}
.text {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 10px 0;
  color: inherit;
  text-decoration: none;
}
.min-w-0 {
  min-width: 0;
}
.flex-none {
  flex: none;
}
</style>
