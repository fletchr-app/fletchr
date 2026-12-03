<script setup lang="ts">
import { onIonViewWillEnter } from '@ionic/vue'
import { useRoute } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import HomeworkGroups from '@/components/HomeworkGroups.vue'
import { useHomework } from '@/composables/useHomework'

// The homework of a team, for its coaches.
const team = Number(useRoute().params.id)
const homework = useHomework()
onIonViewWillEnter(() => void homework.pull())
</script>

<template>
  <AppPage :title="$t('homework.title')">
    <div class="screen">
      <div v-if="homework.offline.value" class="muted">{{ $t('homework.fromPhone') }}</div>
      <AppButton :router-link="`/homework/new?team=${team}`">{{ $t('homework.new') }}</AppButton>
      <HomeworkGroups :team="team" />
    </div>
  </AppPage>
</template>
