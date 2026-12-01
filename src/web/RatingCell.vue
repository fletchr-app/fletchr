<script setup lang="ts">
// One rating in a table: the number on a tint that grows with the rating, "·" when the criterion was not rated.
const props = defineProps<{ rating: number | null; scale: number }>()
const tint = () => `color-mix(in srgb, var(--ion-color-primary) ${Math.round((props.rating! / props.scale) * 45)}%, transparent)`
</script>

<template>
  <td class="rating" :class="{ 'web-muted': rating === null }" :style="rating === null ? undefined : { background: tint() }">{{ rating ?? '·' }}</td>
</template>
