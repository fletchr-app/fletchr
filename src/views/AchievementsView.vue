<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import AppPage from '@/components/AppPage.vue'
import ArcherAchievements from '@/components/ArcherAchievements.vue'
import ErrorText from '@/components/ErrorText.vue'
import { useAchievements } from '@/composables/useAchievements'
import { useAuth } from '@/composables/useAuth'
import { useRemote } from '@/composables/useRemote'
import { profileList } from '@/lib/achievements'

// All achievements of a person (specs/design/achievements.md). Your own from the copy on the phone, with progress; someone
// else's from their profile on the server, only those reached.
const route = useRoute()
const id = Number(route.params.id)
const { api, userId } = useAuth()
const own = id === Number(userId.value)

const mine = useAchievements()
const theirs = useRemote(async () => (own ? null : ((await api.GET('/api/people/{user_id}/', { params: { path: { user_id: id } } })).data ?? null)))
const groups = computed(() => (own ? profileList(mine.list.value, mine.progress.value) : profileList(theirs.data.value?.achievements ?? [], null)))
if (own) void mine.refresh()
</script>

<template>
  <AppPage :title="$t('achievements.title')">
    <div class="screen">
      <template v-if="own">
        <ArcherAchievements :groups="groups" :progress="mine.progress.value" />
      </template>
      <template v-else>
        <ErrorText :message="theirs.error.value" />
        <div v-if="theirs.loading.value && !theirs.data.value">{{ $t('common.loading') }}</div>
        <ArcherAchievements v-else-if="theirs.data.value" :groups="groups" />
      </template>
    </div>
  </AppPage>
</template>
