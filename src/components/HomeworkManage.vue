<script setup lang="ts">
import { alertController } from '@ionic/vue'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import ErrorText from '@/components/ErrorText.vue'
import HomeworkFields from '@/components/HomeworkFields.vue'
import { useAuth } from '@/composables/useAuth'
import { useHomework } from '@/composables/useHomework'
import { errorMessage } from '@/lib/errors'
import type { ShownHomework } from '@/lib/homework-store'
import { homeworkText } from '@/lib/homework-form'

// Changing and withdrawing homework, for one archer or for everyone it was given to. Needs the server.
const props = defineProps<{ rows: ShownHomework[]; group?: boolean }>()
const { t } = useI18n()
const router = useRouter()
const { api } = useAuth()
const homework = useHomework()
const first = () => props.rows[0]!

const editing = ref<{ title: string; description: string; link: string; due_on: string } | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)
function edit() {
  const h = first()
  error.value = null
  editing.value = { title: h.title, description: h.description ?? '', link: h.link ?? '', due_on: h.due_on ?? '' }
}

async function save() {
  const { body, problem } = homeworkText(editing.value!, first().starts_on, !!first().per_week)
  if (!body) return void (error.value = t(problem))
  busy.value = true
  error.value = null
  try {
    const answer = props.group
      ? await api.PATCH('/api/homework/groups/{group}/', { params: { path: { group: first().group } }, body })
      : await api.PATCH('/api/homework/{uid}/', { params: { path: { uid: first().uid } }, body })
    if (answer.data) {
      homework.saved(Array.isArray(answer.data) ? answer.data : [answer.data])
      editing.value = null
    } else error.value = errorMessage(answer.error)
  } catch {
    error.value = t('homework.needsServer')
  }
  busy.value = false
}

async function remove() {
  error.value = null
  const uids = props.rows.map((h) => h.uid)
  try {
    const { response, error: e } = props.group
      ? await api.DELETE('/api/homework/groups/{group}/', { params: { path: { group: first().group } } })
      : await api.DELETE('/api/homework/{uid}/', { params: { path: { uid: first().uid } } })
    if (!response.ok) return void (error.value = errorMessage(e))
    router.back()
    homework.forget(uids)
  } catch {
    error.value = t('homework.needsServer')
  }
}
async function withdraw() {
  const ticked = props.rows.some((h) => h.ticks.length)
  const alert = await alertController.create({
    header: t('homework.withdrawHeader'),
    message: t(ticked ? 'homework.withdrawTicks' : 'homework.withdrawPlain'),
    buttons: [
      { text: t('common.cancel'), role: 'cancel' },
      { text: t('homework.withdraw'), role: 'destructive', handler: () => void remove() },
    ],
  })
  await alert.present()
}
</script>

<template>
  <template v-if="editing">
    <HomeworkFields v-model="editing" :repeating="!!rows[0]!.per_week" />
    <ErrorText :message="error" />
    <AppButton :busy="busy" @click="save">{{ $t('common.save') }}</AppButton>
    <AppButton secondary @click="editing = null">{{ $t('common.cancel') }}</AppButton>
  </template>
  <template v-else>
    <ErrorText :message="error" />
    <AppButton secondary @click="edit">{{ $t(group ? 'homework.editAll' : 'homework.edit') }}</AppButton>
    <AppButton secondary color="danger" @click="withdraw">{{ $t(group ? 'homework.withdrawAll' : 'homework.withdraw') }}</AppButton>
  </template>
</template>
