<script setup lang="ts">
import { alertController } from '@ionic/vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import AchievementMark from '@/components/AchievementMark.vue'
import { achievementName, type ListGroup, type ListItem, type Progress, streakLine } from '@/lib/achievements'

// All achievements of a person, by group (the page AchievementsView, specs/design/achievements.md). Your own: all of them, those
// not reached grey with a bar of how far you are, and the running streak. Someone else's: only those reached. A tap says what it
// is and when it was reached.
const props = defineProps<{ groups: ListGroup[]; progress?: Progress | null }>()
const { t, locale } = useI18n()

const name = (i: ListItem) => achievementName(t, i.mark.key, locale.value)
const share = (i: ListItem) => (i.target ? Math.round(((i.current ?? 0) / i.target) * 100) : 0)
const number = (n: number) => n.toLocaleString(locale.value)
const streak = computed(() => streakLine(t, props.progress ?? null, locale.value))

async function show(i: ListItem) {
  const line = i.reached
    ? t('achievements.reachedOn', { date: new Date(i.reached.reached_at).toLocaleDateString(locale.value) })
    : i.target
      ? t('achievements.soFar', { current: number(i.current ?? 0), target: number(i.target) })
      : t('achievements.notYet')
  const alert = await alertController.create({ header: name(i), message: line, buttons: [{ text: t('common.close'), role: 'cancel' }] })
  await alert.present()
}
</script>

<template>
  <div class="d-flex flex-column gap-3">
    <div v-if="streak" class="muted">{{ streak }}</div>
    <div v-if="!groups.length" class="muted">{{ $t('achievements.none') }}</div>
    <section v-for="g in groups" :key="g.key" class="d-flex flex-column gap-2">
      <h2 class="h6 m-0">{{ $t(`achievements.group.${g.key}`) }}</h2>
      <div class="group">
        <button v-for="i in g.items" :key="i.mark.key" type="button" class="item" :aria-label="name(i)" @click="show(i)">
          <AchievementMark :mark="i.mark" :locked="!i.reached" :size="60" />
          <span v-if="!i.reached && i.target" class="bar" aria-hidden="true"><span :style="{ width: `${share(i)}%` }" /></span>
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 0;
  background: none;
  border: none;
}
.bar {
  width: 46px;
  height: 4px;
  border-radius: 2px;
  background: var(--achievement-locked-light);
  overflow: hidden;
}
.bar > span {
  display: block;
  height: 100%;
  background: var(--ion-color-primary);
}
</style>
