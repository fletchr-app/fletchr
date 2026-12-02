<script setup lang="ts">
import { watchEffect } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import { useWebAuth } from '../useWebAuth'

// With one team there is nothing to choose: straight to its checklists.
const { t } = useI18n()
const router = useRouter()
const { coachedTeams } = useWebAuth()
watchEffect(() => {
  if (coachedTeams.value?.length === 1) void router.replace({ name: 'checklists', params: { team: coachedTeams.value[0]!.id } })
})
</script>

<template>
  <p class="web-muted">{{ t('web.chooseTeam') }}</p>
</template>
