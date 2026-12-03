<script setup lang="ts">
// Lets what is in the slot (`size` px wide and high) pop in once, with a burst behind it: new achievements and badges. With
// reduced motion it is just there.
withDefaults(defineProps<{ size: number; delay?: number }>(), { delay: 0 })

const OPENING_MS = 350 // the window slides in first
const COUNT = 25
const sparks = Array.from({ length: COUNT }, (_, i) => ({
  '--angle': `${(i * 360) / COUNT}deg`,
  '--reach': i % 2 ? 0.75 : 0.95, // of the size, from the middle
  background: `var(--achievement-tier-${(i % 5) + 1}-base)`,
}))
</script>

<template>
  <div class="celebration" :style="{ '--size': `${size}px`, '--delay': `${OPENING_MS + delay}ms` }">
    <div class="sparks" aria-hidden="true"><span v-for="(style, i) in sparks" :key="i" :style="style" /></div>
    <div class="pop"><slot /></div>
  </div>
</template>

<style scoped>
.celebration { position: relative; isolation: isolate; }
.pop { display: flex; }
.sparks { position: absolute; top: 50%; left: 50%; z-index: -1; pointer-events: none; }
.sparks span {
  --w: calc(var(--size) * 0.05);
  position: absolute;
  width: var(--w);
  height: calc(var(--w) * 2);
  margin: calc(var(--w) * -1) calc(var(--w) / -2);
  border-radius: var(--w);
  opacity: 0;
}

@media (prefers-reduced-motion: no-preference) {
  .pop { animation: pop 500ms cubic-bezier(0.3, 1.6, 0.6, 1) var(--delay) backwards; }
  .sparks span { animation: spark 1000ms ease-out calc(var(--delay) + 150ms); }
}
@keyframes pop {
  from { opacity: 0; transform: scale(0.2); }
}
@keyframes spark {
  from { opacity: 1; transform: rotate(var(--angle)) translateY(calc(var(--size) * -0.2)); }
  60% { opacity: 1; }
  to { opacity: 0; transform: rotate(var(--angle)) translateY(calc(var(--size) * var(--reach) * -1)) scale(0.4); }
}
</style>
