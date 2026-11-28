<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import ChipGroup from '@/components/ChipGroup.vue'
import { VISIBILITIES, type Visibility } from '@/lib/log-model'

// Who sees a session: only the archer, also their coaches, or their whole team (the feed). Only the archer's own session on
// this device; the choice is saved with the rest of the screen. A session nobody chose for shows the archer's default from Settings.
const level = defineModel<Visibility>({ required: true })
const { t } = useI18n()
const options = computed(() => VISIBILITIES.map((v) => ({ value: v, label: t(`visibility.${v}`) })))
</script>

<template>
  <div>
    <ChipGroup v-model="level" :label="$t('visibility.sessionLabel')" :options="options" />
    <div class="faint">{{ $t(`visibility.sessionHint.${level}`) }}</div>
  </div>
</template>
