<script setup lang="ts">
import { IonButton } from '@ionic/vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRouter } from 'vue-router'

import HomeworkWhat from '@/components/HomeworkWhat.vue'
import { useHomeworkText } from '@/composables/useHomeworkText'
import { type Homework, weeksOf } from '@/lib/homework'
import { type HomeworkDraft, homeworkText } from '@/lib/homework-form'
import { dayKey } from '@/lib/schedule'

import { confirm } from '../confirm'
import HomeworkFormFields from '../HomeworkFormFields.vue'
import { useLeaveGuard } from '../leave-guard'
import { load } from '../load'
import { useWebAuth } from '../useWebAuth'

// Homework given together (#177): who has done it, week by week when it repeats. Changed for everyone, withdrawn from one or all.
const props = defineProps<{ team: number; group: string }>()
const { t, locale } = useI18n()
const router = useRouter()
const { api } = useWebAuth()
const { day, status, until } = useHomeworkText()

const rows = ref<Homework[] | null>(null)
const error = ref<string | null>(null)
const busy = ref(false)
const today = ref(dayKey(new Date().toISOString()))
const show = (all: Homework[]) => (rows.value = all.filter((h) => h.group === props.group && h.team === props.team).sort((a, b) => a.archer_name.localeCompare(b.archer_name)))

async function loadRows() {
  const r = await load(() => api.GET('/api/homework/'))
  today.value = dayKey(new Date().toISOString())
  if ('error' in r) error.value = r.error
  else show(r.data)
}
void loadRows()

const first = computed(() => rows.value?.[0])
/** The weeks that have begun. One archer may have a later last day than the others, so the longest row says how many. */
const weeks = computed(() =>
  (rows.value ?? [])
    .map(weeksOf)
    .reduce((a, b) => (b.length > a.length ? b : a), [])
    .filter((w) => w.from <= today.value),
)
const shortDay = (iso: string) => new Date(`${iso}T00:00`).toLocaleDateString(locale.value, { day: 'numeric', month: 'short' })
const comments = (h: Homework) => h.ticks.filter((x) => x.comment)
/** What the coach changed for this archer alone (in the app). */
const own = (h: Homework) => [h.title !== first.value!.title ? h.title : '', h.due_on !== first.value!.due_on ? until(h) : ''].filter(Boolean).join(' · ')

const editing = ref<HomeworkDraft | null>(null)
const draftOf = (h: Homework): HomeworkDraft => ({ title: h.title, description: h.description ?? '', link: h.link ?? '', due_on: h.due_on ?? '' })
function edit() {
  error.value = null
  editing.value = draftOf(first.value!)
}
async function save() {
  const { body, problem } = homeworkText(editing.value!, first.value!.starts_on, !!first.value!.per_week)
  if (!body) return void (error.value = t(problem))
  busy.value = true
  error.value = null
  const r = await load(() => api.PATCH('/api/homework/groups/{group}/', { params: { path: { group: props.group } }, body }))
  busy.value = false
  if ('error' in r) return void (error.value = r.error)
  editing.value = null
  show(r.data)
}
useLeaveGuard(
  () => !!editing.value && !!first.value && JSON.stringify(editing.value) !== JSON.stringify(draftOf(first.value)),
  () => t('webHomework.unsaved'),
)

/** From one archer, or from everyone. */
async function withdraw(h?: Homework) {
  const from = h ? [h] : rows.value!
  const title = (h ?? first.value!).title
  const what = from.length === 1 ? t('webHomework.withdrawOne', { title, name: from[0]!.archer_name }) : t('webHomework.withdrawMany', { title, n: from.length })
  const message = from.some((x) => x.ticks.length) ? `${what} ${t('homework.withdrawTicks')}` : what
  if (!(await confirm(t('homework.withdrawHeader'), message, t('homework.withdraw'), 'destructive'))) return
  busy.value = true
  error.value = null
  const { response } = await (
    h ? api.DELETE('/api/homework/{uid}/', { params: { path: { uid: h.uid } } }) : api.DELETE('/api/homework/groups/{group}/', { params: { path: { group: props.group } } })
  ).catch(() => ({ response: null }))
  busy.value = false
  if (!response?.ok) return void (error.value = response ? t('webHomework.notWithdrawn') : t('common.serverNotReachable'))
  if (from.length === rows.value!.length) return void (await router.replace({ name: 'homework', params: { team: props.team } }))
  rows.value = rows.value!.filter((x) => x.uid !== h!.uid)
}
</script>

<template>
  <header class="web-page-head">
    <RouterLink :to="{ name: 'homework', params: { team } }" class="web-muted small web-back">{{ t('webHomework.back') }}</RouterLink>
    <h1 v-if="!first">{{ t('homework.title') }}</h1>
    <HomeworkWhat v-else-if="!editing" :homework="first" />
  </header>
  <p v-if="rows === null && !error" class="web-muted">{{ t('common.loading') }}</p>
  <p v-else-if="rows?.length === 0" class="web-muted">{{ t('homework.notFound') }}</p>
  <form v-if="editing && first" class="web-form web-homework-edit" @submit.prevent="save">
    <HomeworkFormFields v-model="editing" :repeating="!!first.per_week" />
    <div class="d-flex gap-2 web-button-row">
      <IonButton type="submit" :disabled="busy">{{ t('common.save') }}</IonButton>
      <IonButton fill="outline" :disabled="busy" @click="editing = null">{{ t('common.cancel') }}</IonButton>
    </div>
  </form>
  <div v-else-if="first" class="d-flex gap-2 web-button-row">
    <IonButton size="small" fill="outline" :disabled="busy" @click="edit">{{ t(rows!.length > 1 ? 'homework.editAll' : 'homework.edit') }}</IonButton>
    <IonButton size="small" fill="outline" color="danger" :disabled="busy" @click="withdraw()">{{ t(rows!.length > 1 ? 'homework.withdrawAll' : 'homework.withdraw') }}</IonButton>
  </div>
  <div v-if="error" class="text-danger mt-2" role="alert">{{ error }}</div>

  <template v-if="first">
    <div class="web-scroll-x mt-3">
      <table class="web-table">
        <thead>
          <tr>
            <th>{{ t('web.archerColumn') }}</th>
            <th>{{ t('webHomework.status') }}</th>
            <th v-for="w in weeks" :key="w.from" class="num text-nowrap" :title="`${day(w.from)} – ${day(w.to)}`">{{ shortDay(w.from) }}</th>
            <th>{{ t('webHomework.comments') }}</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="h in rows" :key="h.uid">
            <td>
              {{ h.archer_name }}
              <div v-if="own(h)" class="web-muted small">{{ own(h) }}</div>
            </td>
            <td>{{ status(h, today) || t('homework.open') }}</td>
            <td v-for="(w, i) in weeks" :key="w.from" class="num">
              <span v-if="weeksOf(h)[i]" :class="{ 'web-reached': weeksOf(h)[i]!.done >= weeksOf(h)[i]!.target }">{{ weeksOf(h)[i]!.done }}/{{ weeksOf(h)[i]!.target }}</span>
            </td>
            <td>
              <div v-for="c in comments(h)" :key="c.day"><span class="web-muted small">{{ shortDay(c.day) }}</span> {{ c.comment }}</div>
            </td>
            <td class="text-end">
              <button v-if="rows!.length > 1 && !editing" type="button" class="web-action web-link-button" :disabled="busy" @click="withdraw(h)">{{ t('homework.withdraw') }}</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="web-muted small mt-3">{{ t(first.per_week ? 'webHomework.weeksHint' : 'webHomework.tickHint') }}</p>
  </template>
</template>

<style scoped>
.web-homework-edit {
  max-width: 560px;
}
.web-reached {
  font-weight: 600;
  color: var(--ion-color-success-shade);
}
</style>
