<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import type { components } from '@/lib/api-types'
import { canHaveLists } from '@/lib/checklist'

import ArcherNotes from '../ArcherNotes.vue'
import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

type Member = components['schemas']['Member']

// Coach notes (#207): the team's archers on the left, the notes about the chosen one on the right. Notes about yourself are in the app.
const props = defineProps<{ team: number; archer?: number }>()
const { t } = useI18n()
const { api, me } = useWebAuth()

const members = ref<Member[] | null>(null)
const error = ref<string | null>(null)
const archers = computed(() => members.value?.filter((m) => canHaveLists(m) && m.user_id !== me.value?.id).sort((a, b) => a.name.localeCompare(b.name)) ?? null)
const chosen = computed(() => archers.value?.find((a) => a.user_id === props.archer))

watch(
  () => props.team,
  async (team) => {
    members.value = error.value = null
    const r = await load(() => api.GET('/api/teams/{team_id}/members/', { params: { path: { team_id: team } } }))
    if (team !== props.team) return
    if ('error' in r) error.value = r.error
    else members.value = r.data
  },
  { immediate: true },
)
</script>

<template>
  <header class="web-page-head">
    <h1>{{ t('notes.coachNotes') }}</h1>
  </header>
  <div v-if="error" class="text-danger" role="alert">{{ error }}</div>
  <p v-else-if="archers === null" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="archers.length === 0" class="web-muted">{{ t('web.noArchers') }}</p>
  <div v-else class="web-notes">
    <nav :aria-label="t('event.archers')">
      <RouterLink v-for="a in archers" :key="a.user_id" :to="{ name: 'notes', params: { team, archer: a.user_id } }" class="web-link">{{ a.name }}</RouterLink>
    </nav>
    <div>
      <ArcherNotes v-if="chosen" :key="`${team}-${chosen.user_id}`" :team="team" :archer="chosen.user_id" :name="chosen.name" />
      <p v-else class="web-muted">{{ t('webNotes.choose') }}</p>
    </div>
  </div>
</template>

<style scoped>
.web-notes {
  display: grid;
  grid-template-columns: 200px minmax(0, 760px);
  gap: 32px;
  align-items: start;
}
</style>
