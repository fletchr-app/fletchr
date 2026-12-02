<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { useElementWidth } from '@/composables/useElementWidth'
import { brokenLine, dots, trendDomain } from '@/lib/team-stats'

type Row = { user_id: number; name: string; averages?: (number | null)[] | null }

const HEIGHT = 260
const TOP = 14
const AXIS = 24
const LEFT = 34
const RIGHT = 120 // room for the name at the end of the chosen line

// The weekly averages of the team on one face and distance: one line per archer. With 5 to 20 archers a colour each
// cannot be told apart, so all lines are grey and the chosen archer (a click on the line or on the name in the table) is
// drawn in the series colour with their name at the end.
const props = defineProps<{ weeks: string[]; rows: Row[]; maxValue: number; chosen: number | null }>()
const emit = defineEmits<{ choose: [userId: number | null] }>()
const { t, locale } = useI18n()

const box = ref<HTMLElement | null>(null)
const width = useElementWidth(box)
const domain = computed(() => trendDomain(props.rows, props.maxValue))
const plotH = HEIGHT - TOP - AXIS
const plotW = computed(() => width.value - LEFT - RIGHT)
const x = (i: number) => LEFT + (props.weeks.length === 1 ? plotW.value / 2 : (i / (props.weeks.length - 1)) * plotW.value)
const y = (v: number) => TOP + plotH * (1 - (v - domain.value!.lo) / (domain.value!.hi - domain.value!.lo))
const date = (iso: string) => {
  const [yy, m, d] = iso.split('-').map(Number)
  return new Date(yy!, m! - 1, d).toLocaleDateString(locale.value, { day: 'numeric', month: 'short' })
}
// About six week labels, whatever the period.
const labelled = computed(() => {
  const step = Math.max(1, Math.ceil(props.weeks.length / 6))
  return props.weeks.flatMap((w, i) => ((props.weeks.length - 1 - i) % step === 0 ? [{ i, w }] : []))
})
const lines = computed(() =>
  props.rows
    .filter((r) => r.averages?.some((v) => v != null))
    .map((r) => ({ id: r.user_id, name: r.name, d: brokenLine(r.averages!, x, y), dots: dots(r.averages!) })),
)
const others = computed(() => lines.value.filter((l) => l.id !== props.chosen))
const picked = computed(() => lines.value.find((l) => l.id === props.chosen) ?? null)
const lastDot = computed(() => picked.value?.dots[picked.value.dots.length - 1])
</script>

<template>
  <div class="chart-card">
    <div v-if="!domain" class="web-muted">{{ t('webStats.noAverages') }}</div>
    <div v-else ref="box" :style="{ height: `${HEIGHT}px` }">
      <svg v-if="width > 0" :width="width" :height="HEIGHT" role="img" :aria-label="t('webStats.chartLabel')">
        <line v-for="v in domain.ticks" :key="`g${v}`" :x1="LEFT" :x2="width - RIGHT" :y1="y(v)" :y2="y(v)" :class="v === domain.lo ? 'chart-baseline' : 'chart-grid'" />
        <text v-for="v in domain.ticks" :key="`t${v}`" :x="LEFT - 6" :y="y(v) + 4" text-anchor="end" class="chart-tick">{{ v }}</text>
        <text v-for="l in labelled" :key="l.w" :x="x(l.i)" :y="HEIGHT - 6" text-anchor="middle" class="chart-tick">{{ date(l.w) }}</text>
        <g v-for="l in others" :key="l.id" class="team-line" @click="emit('choose', l.id)">
          <title>{{ l.name }}</title>
          <path :d="l.d" class="team-line-path" />
          <circle v-for="p in l.dots" :key="p.i" :cx="x(p.i)" :cy="y(p.v)" r="2" class="team-line-dot" />
          <path :d="l.d" class="team-line-hit" />
        </g>
        <g v-if="picked" class="team-line chosen" @click="emit('choose', null)">
          <title>{{ picked.name }}</title>
          <path :d="picked.d" class="chart-series-line" />
          <g v-for="p in picked.dots" :key="p.i">
            <circle :cx="x(p.i)" :cy="y(p.v)" r="4" class="chart-series-fill" />
            <title>{{ `${date(weeks[p.i]!)}: ${p.v.toFixed(2)}` }}</title>
          </g>
          <text v-if="lastDot" :x="x(lastDot.i) + 8" :y="y(lastDot.v) + 4" class="team-line-name">{{ picked.name }}</text>
        </g>
      </svg>
    </div>
    <div v-if="domain" style="color: var(--chart-muted)">{{ t('webStats.chartNote', { lo: domain.lo }) }}</div>
  </div>
</template>

<style scoped>
.team-line {
  cursor: pointer;
}
.team-line-path {
  fill: none;
  stroke: var(--chart-muted);
  stroke-width: 1.5;
  opacity: 0.6;
}
.team-line-dot {
  fill: var(--chart-muted);
  opacity: 0.6;
}
.team-line-hit {
  fill: none;
  stroke: transparent;
  stroke-width: 10;
}
.team-line:hover .team-line-path,
.team-line:hover .team-line-dot {
  opacity: 1;
}
.team-line-name {
  fill: var(--chart-primary);
  font-size: 12px;
  font-weight: 600;
}
</style>
