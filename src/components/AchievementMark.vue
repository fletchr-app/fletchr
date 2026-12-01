<script setup lang="ts">
import { computed, useId } from 'vue'

import type { Mark, Shape } from '@/lib/achievements'

// One achievement as a stylised mark (specs/design/achievements.md): the group's shape, coloured by the step (bronze, silver,
// gold, sapphire, ruby; grey when not reached yet), with the number in the middle. The colours are in main.css (--achievement-*).
// Imports nothing that pulls in Capacitor.
const props = withDefaults(defineProps<{ mark: Mark; size?: number; locked?: boolean; title?: string }>(), { size: 56 })

type Outline = { d: string; centre: [number, number]; textY: number; scale: number }
const SHAPES: Record<Shape, Outline> = {
  shield: { d: 'M50,8 L86,19 V47 C86,70 70,84 50,92 C30,84 14,70 14,47 V19 Z', centre: [50, 50], textY: 60, scale: 1 },
  hex: { d: 'M50,7 L87,28.5 V71.5 L50,93 L13,71.5 V28.5 Z', centre: [50, 50], textY: 59, scale: 1 },
  star: { d: 'M50,9 L64.1,33.6 L91.8,39.4 L72.8,60.4 L75.9,88.6 L50,77 L24.1,88.6 L27.2,60.4 L8.2,39.4 L35.9,33.6 Z', centre: [50, 55], textY: 64, scale: 0.8 },
  cup: { d: 'M27,12 H73 V38 C73,55 63,64 50,64 C37,64 27,55 27,38 Z', centre: [50, 38], textY: 46, scale: 0.78 },
  flame: { d: 'M50,6 C57,21 79,33 79,60 C79,80 66,93 50,93 C34,93 21,80 21,60 C21,46 28,37 34,29 C36,39 40,44 45,46 C42,31 44,18 50,6 Z', centre: [50, 62], textY: 73, scale: 0.85 },
}

const clip = `achievement-${useId()}`
const shape = computed(() => SHAPES[props.mark.shape])
const tone = computed(() => (props.locked ? 'locked' : `tier-${props.mark.tier + 1}`))
const fontSize = computed(() => (props.mark.label.length <= 2 ? 32 : props.mark.label.length === 3 ? 25 : 20) * shape.value.scale)
const inner = computed(() => {
  const [x, y] = shape.value.centre
  return `translate(${x} ${y}) scale(.78) translate(${-x} ${-y})`
})
</script>

<template>
  <svg :class="['achievement-mark', tone]" viewBox="0 0 100 100" :width="size" :height="size" :role="title ? 'img' : undefined" :aria-hidden="title ? undefined : 'true'">
    <title v-if="title">{{ title }}</title>
    <template v-if="mark.shape === 'cup'">
      <path d="M28,19 H17 C17,36 22,45 32,48 M72,19 H83 C83,36 78,45 68,48" class="rim-line" fill="none" stroke-width="6" stroke-linecap="round" />
      <rect x="44" y="62" width="12" height="14" class="rim" />
      <rect x="29" y="75" width="42" height="15" rx="4" class="rim" />
      <rect x="33" y="79" width="34" height="7" rx="2" class="base" />
    </template>
    <path :d="shape.d" class="rim rim-line" stroke-width="7" stroke-linejoin="round" />
    <clipPath :id="clip"><path :d="shape.d" :transform="inner" /></clipPath>
    <path :d="shape.d" :transform="inner" class="light" />
    <polygon points="58,0 100,0 100,100 38,100" class="base" :clip-path="`url(#${clip})`" />
    <text x="50" :y="shape.textY" text-anchor="middle" class="label" :font-size="fontSize">{{ mark.label }}</text>
  </svg>
</template>

<style scoped>
.achievement-mark {
  flex: none;
  --dark: var(--achievement-tier-1-dark);
  --base: var(--achievement-tier-1-base);
  --light: var(--achievement-tier-1-light);
}
.tier-2 {
  --dark: var(--achievement-tier-2-dark);
  --base: var(--achievement-tier-2-base);
  --light: var(--achievement-tier-2-light);
}
.tier-3 {
  --dark: var(--achievement-tier-3-dark);
  --base: var(--achievement-tier-3-base);
  --light: var(--achievement-tier-3-light);
}
.tier-4 {
  --dark: var(--achievement-tier-4-dark);
  --base: var(--achievement-tier-4-base);
  --light: var(--achievement-tier-4-light);
}
.tier-5 {
  --dark: var(--achievement-tier-5-dark);
  --base: var(--achievement-tier-5-base);
  --light: var(--achievement-tier-5-light);
}
.locked {
  --dark: var(--achievement-locked-dark);
  --base: var(--achievement-locked-base);
  --light: var(--achievement-locked-light);
}
.rim {
  fill: var(--dark);
}
.rim-line {
  stroke: var(--dark);
}
.base {
  fill: var(--base);
}
.light {
  fill: var(--light);
}
.label {
  fill: var(--dark);
  font-family: system-ui, sans-serif;
  font-weight: 700;
}
</style>
