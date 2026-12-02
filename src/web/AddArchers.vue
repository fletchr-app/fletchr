<script setup lang="ts">
import { IonButton, IonInput, IonTextarea } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { eachInTurn } from '@/lib/checklist'
import { namesFromList, type ListedName } from '@/lib/team-admin'

import { load } from './load'
import { useWebAuth } from './useWebAuth'

// Archers without an account, for a course: one name at a time (Enter adds it and clears the field for the next), or a
// pasted list, one name per line, with a preview that marks names the team has already. A list is added one after the
// other with progress, as assigning a checklist; what failed can be tried again.
const props = defineProps<{ team: number; teamNames: string[] }>()
const emit = defineEmits<{ added: [] }>()
const { t } = useI18n()
const { api } = useWebAuth()

const name = ref('')
const added = ref<string[]>([])
const error = ref<string | null>(null)
const busy = ref(false)

const create = (who: string) => load(() => api.POST('/api/teams/{team_id}/archers/', { params: { path: { team_id: props.team } }, body: { name: who } }))

async function addOne() {
  const who = name.value.trim()
  if (!who || busy.value) return
  busy.value = true
  error.value = null
  const result = await create(who)
  busy.value = false
  if ('error' in result) return void (error.value = result.error)
  added.value = [...added.value, who]
  name.value = ''
  emit('added')
}

const pasting = ref(false)
const text = ref('')
const listed = computed(() => namesFromList(text.value, props.teamNames))
const toAdd = computed(() => listed.value.filter((n) => n.problem === null))
const running = ref(false)
const done = ref(0)
const total = ref(0)
const failed = ref<ListedName[]>([])
const addedCount = ref<number | null>(null)

async function addList(targets: ListedName[]) {
  running.value = true
  failed.value = []
  addedCount.value = null
  done.value = 0
  total.value = targets.length
  failed.value = await eachInTurn(targets, async (n) => !('error' in (await create(n.name))), (n) => (done.value = n))
  addedCount.value = targets.length - failed.value.length
  running.value = false
  // What is left in the field is what failed, so trying again or fixing a name starts from there.
  text.value = failed.value.map((n) => n.name).join('\n')
  emit('added')
}
</script>

<template>
  <section class="web-section">
    <h2>{{ t('webMembers.addTitle') }}</h2>
    <p class="web-muted small">{{ t('teams.addArcherMessage') }}</p>
    <form class="d-flex align-items-center gap-2 web-add-row" @submit.prevent="addOne">
      <IonInput
        v-model="name"
        :label="t('teams.namePlaceholder')"
        label-placement="stacked"
        fill="outline"
        autocapitalize="words"
        :maxlength="150"
        :disabled="busy || running"
        @keydown.enter.prevent="addOne"
      />
      <IonButton type="submit" :disabled="busy || running || !name.trim()">{{ t('teams.add') }}</IonButton>
    </form>
    <div v-if="error" class="text-danger mt-1" role="alert">{{ error }}</div>
    <p v-if="added.length" class="web-muted small mt-1" role="status">{{ t('webMembers.addedNow', { names: added.join(', ') }) }}</p>

    <button v-if="!pasting" type="button" class="web-link-button web-action ms-0 mt-2" @click="pasting = true">{{ t('webMembers.pasteList') }}</button>
    <div v-else class="mt-3 web-paste">
      <IonTextarea
        v-model="text"
        :label="t('webMembers.pasteLabel')"
        label-placement="stacked"
        fill="outline"
        :rows="6"
        :auto-grow="true"
        :disabled="running"
        :placeholder="t('webMembers.pastePlaceholder')"
      />
      <ul v-if="listed.length" class="web-paste-list">
        <li v-for="(n, i) in listed" :key="i" :class="{ 'web-muted': n.problem }">
          {{ n.name.length > 60 ? `${n.name.slice(0, 60)}…` : n.name }}
          <span v-if="n.problem" class="small"> · {{ t(`webMembers.problem.${n.problem}`) }}</span>
        </li>
      </ul>
      <div class="d-flex align-items-center gap-3 mt-2 web-button-row">
        <IonButton :disabled="running || toAdd.length === 0" @click="addList(toAdd)">{{ t('webMembers.addN', { n: toAdd.length }, toAdd.length) }}</IonButton>
        <span v-if="running" class="web-muted" role="status">{{ t('webMembers.adding', { done, total }) }}</span>
        <span v-else-if="addedCount !== null" role="status">{{ t('webMembers.addedN', { n: addedCount }, addedCount) }}</span>
      </div>
      <div v-if="failed.length && !running" class="text-danger mt-2" role="alert">
        {{ t('webMembers.addFailed', { names: failed.map((n) => n.name).join(', ') }) }}
        <IonButton size="small" fill="outline" class="ms-2" @click="addList(failed)">{{ t('web.tryAgain') }}</IonButton>
      </div>
    </div>
  </section>
</template>

<style scoped>
.web-add-row {
  max-width: 480px;
}
.web-add-row ion-input {
  flex: 1;
}
.web-add-row ion-button {
  flex-shrink: 0;
}
.web-paste {
  max-width: 480px;
}
.web-paste-list {
  margin: 12px 0 0;
  padding-left: 20px;
  max-height: 260px;
  overflow-y: auto;
}
</style>
