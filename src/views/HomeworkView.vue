<script setup lang="ts">
import { IonButton, IonIcon, IonItem, IonLabel, IonList, onIonViewWillEnter } from '@ionic/vue'
import { closeOutline } from 'ionicons/icons'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import AppButton from '@/components/AppButton.vue'
import AppPage from '@/components/AppPage.vue'
import FormField from '@/components/FormField.vue'
import HomeworkManage from '@/components/HomeworkManage.vue'
import HomeworkWhat from '@/components/HomeworkWhat.vue'
import { useHomework, useToday } from '@/composables/useHomework'
import { useHomeworkText } from '@/composables/useHomeworkText'
import { stateOf } from '@/lib/homework'

// One archer's homework. The archer ticks it off, also for an earlier day and with a comment; the coach reads that, changes and
// withdraws it, and ticks for an archer without an account.
const uid = useRoute().params.uid as string
const { t } = useI18n()
const homework = useHomework()
const today = useToday()
const { day, status } = useHomeworkText()
const h = computed(() => homework.all.value.find((x) => x.uid === uid))
const checked = ref(false)
onIonViewWillEnter(async () => {
  await homework.refresh(uid)
  checked.value = true
})
const coach = computed(() => !!h.value && homework.coaches(h.value))
const together = computed(() => (coach.value ? homework.all.value.filter((x) => x.group === h.value!.group).length : 0))
const canTick = computed(() => !!h.value && homework.canTick(h.value))

const where = computed(() =>
  h.value ? [coach.value ? h.value.archer_name : '', status(h.value, today.value), h.value.waiting ? t('homework.notSent') : ''].filter(Boolean).join(' · ') : '',
)

const last = computed(() => (h.value?.per_week && h.value.due_on && h.value.due_on < today.value ? h.value.due_on : today.value))
const picked = ref<string | null>(null) // none: today, or the last day once it is over
const which = computed({ get: () => picked.value ?? last.value, set: (v) => (picked.value = v) })
const dayOk = computed(() => !!h.value && which.value >= h.value.starts_on && which.value <= last.value)
const comment = ref('')
function done() {
  // A day ticked again without a comment keeps the one it has.
  const before = h.value?.ticks.find((x) => x.day === which.value)?.comment
  homework.tick(uid, which.value, true, comment.value.trim() || before)
  comment.value = ''
  picked.value = null
}
</script>

<template>
  <AppPage :title="$t('homework.title')">
    <div class="screen">
      <div v-if="homework.offline.value && h" class="muted">{{ $t('homework.fromPhone') }}</div>
      <div v-if="!h" class="muted">{{ !checked ? $t('common.loading') : homework.offline.value ? $t('common.serverNotReachable') : $t('homework.notFound') }}</div>
      <template v-else>
        <HomeworkWhat :homework="h" />
        <div v-if="where">{{ where }}</div>
        <template v-if="canTick && stateOf(h, today) !== 'done'">
          <FormField v-model="comment" :label="$t('homework.comment')" capitalize="sentences" />
          <FormField v-model="which" type="date" :label="$t('homework.day')" />
          <div v-if="!dayOk" class="text-danger">{{ $t('homework.badDay', { from: day(h.starts_on), to: day(last) }) }}</div>
          <AppButton :disabled="!dayOk" @click="done">{{ $t('homework.markDone') }}</AppButton>
        </template>
        <section v-if="h.ticks.length" class="d-flex flex-column gap-2">
          <h2 class="h5 m-0">{{ $t('homework.ticks') }}</h2>
          <IonList inset class="m-0">
            <IonItem v-for="tick in [...h.ticks].reverse()" :key="tick.day" lines="full">
              <IonLabel class="ion-text-wrap">
                {{ day(tick.day) }}
                <p v-if="tick.comment">{{ tick.comment }}</p>
              </IonLabel>
              <IonButton v-if="canTick" slot="end" fill="clear" :aria-label="$t('homework.untick')" @click="homework.tick(uid, tick.day, false)"><IonIcon slot="icon-only" :icon="closeOutline" /></IonButton>
            </IonItem>
          </IonList>
        </section>
        <template v-if="coach">
          <AppButton v-if="together > 1" secondary :router-link="`/homework/groups/${h.group}`">{{ $t('homework.givenTogether', { n: together }) }}</AppButton>
          <HomeworkManage :rows="[h]" />
        </template>
      </template>
    </div>
  </AppPage>
</template>
