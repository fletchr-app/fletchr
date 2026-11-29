<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'

import AppPage from '@/components/AppPage.vue'
import ArcherMenu from '@/components/ArcherMenu.vue'
import ArcherProfile from '@/components/ArcherProfile.vue'
import AvatarEditor from '@/components/AvatarEditor.vue'
import { usePersonProfile } from '@/composables/useProfile'

// Someone's profile, the same page for everyone (specs/design/one-profile.md): the profile component with what the server lets
// this viewer see. Their coach also gets the archer menu in the app bar (ArcherMenu) and, for an archer without an account, can log
// sessions for them and manage the profile. Yourself: the Du tab (the router sends you there).
const route = useRoute()
const id = Number(route.params.id)
const name = route.query.name as string | undefined

const data = usePersonProfile(id, name ?? '')
const menuError = ref<string | null>(null)
const avatarEditor = ref<InstanceType<typeof AvatarEditor> | null>(null)
// A new training: a full session for an archer without an account, an opened one (photos, videos, notes) for the others.
const newTraining = computed(() => {
  if (!data.archer) return undefined
  const base = `/training/new?for=${id}&name=${encodeURIComponent(data.name)}`
  return data.managed ? base : `${base}&open=1&managed=0`
})
</script>

<template>
  <AppPage :title="data.name || $t('archer.defaultTitle')">
    <!-- The menu has entries only for a profile without an account and for an archer under 18 (consent). -->
    <template v-if="data.coach && (data.managed || data.consent)" #actions>
      <ArcherMenu :archer="data.archer" :archer-id="id" :name="data.name" @changed="data.reloadArcher" @renamed="data.reloadArcher" @picture="avatarEditor?.choose()" @error="menuError = $event" />
    </template>
    <AvatarEditor
      v-if="data.archer?.managed && data.archer.team_id"
      ref="avatarEditor"
      bare
      :name="data.name"
      :url="data.avatarUrl"
      :allowed="data.avatarAllowed"
      :archer="{ teamId: data.archer.team_id, userId: id }"
      @changed="data.reloadArcher"
    />
    <ArcherProfile :data="data" :new-training="newTraining" :archer-menu-error="menuError" />
  </AppPage>
</template>
