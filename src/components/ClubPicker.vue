<script setup lang="ts">
import {
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonItem,
  IonLabel,
  IonList,
  IonModal,
  IonSearchbar,
  IonSelect,
  IonSelectOption,
  IonTitle,
  IonToolbar,
} from '@ionic/vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import FormField from '@/components/FormField.vue'
import { choiceOrder, findAssociation, NEEDS_WORDS } from '@/lib/associations'
import { clubPlace, countryChoices, MIN_QUERY, type Club, type ClubApi } from '@/lib/clubs'

// Choosing a club from the list on the server (#229), or adding one: name, country, town and, if known, its associations.
// Similar names come back first ("Did you mean ...?"). The API is passed in: the app and the browser have their own client.
const props = defineProps<{ open: boolean; clubs: ClubApi }>()
const emit = defineEmits<{ close: []; pick: [club: Club] }>()
const { t, locale } = useI18n()

const query = ref('')
const found = ref<Club[]>([])
const searched = ref(false)
const failed = ref(false)
const making = ref(false)
const form = ref({ name: '', country: 'DE', town: '', associations: [] as string[] })
const similar = ref<Club[]>([])
const problem = ref('')
const busy = ref(false)

const countries = computed(() => countryChoices(locale.value))
const choices = computed(() => choiceOrder(locale.value))
const place = (c: Club) => clubPlace(c, locale.value)

function associationName(key: string): string {
  if (NEEDS_WORDS.includes(key)) return t(`competition.assoc.${key}`)
  return findAssociation(key)?.short ?? key
}

watch(
  () => props.open,
  (open) => {
    if (!open) return
    query.value = ''
    found.value = []
    searched.value = false
    making.value = false
    similar.value = []
    problem.value = ''
  },
)

let timer: ReturnType<typeof setTimeout> | undefined
let asked = 0
watch(query, (q) => {
  clearTimeout(timer)
  if (q.trim().length < MIN_QUERY) {
    found.value = []
    searched.value = false
    return
  }
  timer = setTimeout(async () => {
    const mine = ++asked
    failed.value = false
    const result = await props.clubs.search(q.trim()).catch(() => null)
    if (mine !== asked) return // a newer search is on its way
    if (result === null) failed.value = true
    else found.value = result
    searched.value = true
  }, 300)
})

function startNew() {
  form.value = { name: query.value.trim(), country: 'DE', town: '', associations: [] }
  similar.value = []
  problem.value = ''
  making.value = true
}

async function save(force = false) {
  const f = form.value
  if (!f.name.trim() || !f.town.trim()) {
    problem.value = t('clubs.needsNameAndTown')
    return
  }
  busy.value = true
  problem.value = ''
  const result = await props.clubs.create({ name: f.name.trim(), country: f.country, town: f.town.trim(), associations: f.associations, force }).catch(() => null)
  busy.value = false
  if (result === null) problem.value = t('clubs.notSaved')
  else if (result.club) emit('pick', result.club)
  else {
    similar.value = result.similar
    sameOne.value = result.exists
  }
}

// The same name in the same town is never made twice: then there is nothing to make "anyway".
const sameOne = ref(false)

// The keyboard opens with the sheet: typing is the first thing to do here.
const searchbar = ref<InstanceType<typeof IonSearchbar> | null>(null)
function focusSearch() {
  ;(searchbar.value?.$el as HTMLIonSearchbarElement | undefined)?.setFocus()
}
</script>

<template>
  <IonModal :is-open="open" :initial-breakpoint="1" :breakpoints="[0, 1]" @did-present="focusSearch" @did-dismiss="emit('close')">
    <IonHeader>
      <IonToolbar>
        <IonTitle>{{ making ? $t('clubs.newTitle') : $t('clubs.chooseTitle') }}</IonTitle>
        <IonButtons slot="end"><IonButton @click="emit('close')">{{ $t('common.cancel') }}</IonButton></IonButtons>
      </IonToolbar>
    </IonHeader>
    <IonContent>
      <template v-if="!making">
        <IonSearchbar ref="searchbar" v-model="query" :placeholder="$t('clubs.search')" :debounce="0" />
        <IonList v-if="found.length">
          <IonItem v-for="c in found" :key="c.id" button :detail="false" @click="emit('pick', c)">
            <IonLabel>
              <h3>{{ c.name }}</h3>
              <p>{{ place(c) }}<template v-if="!c.confirmed && c.mine"> · {{ $t('clubs.unconfirmed') }}</template></p>
            </IonLabel>
          </IonItem>
        </IonList>
        <div class="screen">
          <div v-if="query.trim().length < 2" class="muted">{{ $t('clubs.typeToSearch') }}</div>
          <div v-else-if="failed" class="muted">{{ $t('common.serverNotReachable') }}</div>
          <div v-else-if="searched && !found.length" class="muted">{{ $t('clubs.noneFound') }}</div>
          <div v-if="searched" class="d-flex flex-column gap-1">
            <div class="faint">{{ $t('clubs.notInList') }}</div>
            <IonButton fill="outline" class="align-self-start m-0" @click="startNew">{{ $t('clubs.addNew') }}</IonButton>
          </div>
        </div>
      </template>

      <div v-else class="screen d-flex flex-column gap-3">
        <template v-if="similar.length">
          <div class="fw-semibold">{{ $t('clubs.didYouMean') }}</div>
          <IonList class="m-0">
            <IonItem v-for="c in similar" :key="c.id" button :detail="false" @click="emit('pick', c)">
              <IonLabel>
                <h3>{{ c.name }}</h3>
                <p>{{ place(c) }}</p>
              </IonLabel>
            </IonItem>
          </IonList>
          <div v-if="sameOne" class="faint">{{ $t('clubs.alreadyThere') }}</div>
          <div class="d-flex gap-2 flex-wrap">
            <IonButton v-if="!sameOne" fill="outline" class="m-0" :disabled="busy" @click="save(true)">{{ $t('clubs.addAnyway') }}</IonButton>
            <IonButton fill="clear" class="m-0" @click="similar = []">{{ $t('clubs.back') }}</IonButton>
          </div>
        </template>
        <template v-else>
          <FormField v-model="form.name" :label="$t('clubs.name')" capitalize="words" />
          <IonSelect
            v-model="form.country"
            :label="$t('clubs.country')"
            label-placement="stacked"
            fill="outline"
            interface="action-sheet"
            :cancel-text="$t('common.cancel')"
          >
            <IonSelectOption v-for="c in countries" :key="c.code" :value="c.code">{{ c.name }}</IonSelectOption>
          </IonSelect>
          <FormField v-model="form.town" :label="$t('clubs.town')" capitalize="words" />
          <IonSelect
            v-model="form.associations"
            :label="$t('clubs.associations')"
            label-placement="stacked"
            fill="outline"
            multiple
            :selected-text="form.associations.map(associationName).join(', ') || undefined"
            :placeholder="$t('clubs.associationsUnknown')"
            :cancel-text="$t('common.cancel')"
            :ok-text="$t('common.ok')"
          >
            <IonSelectOption v-for="a in choices" :key="a.key" :value="a.key">{{ associationName(a.key) }}</IonSelectOption>
          </IonSelect>
          <div class="faint">{{ $t('clubs.newHint') }}</div>
          <div v-if="problem" class="text-danger">{{ problem }}</div>
          <div class="d-flex gap-2 flex-wrap">
            <IonButton class="m-0" :disabled="busy" @click="save(false)">{{ $t('clubs.add') }}</IonButton>
            <IonButton fill="clear" class="m-0" @click="making = false">{{ $t('clubs.back') }}</IonButton>
          </div>
        </template>
      </div>
    </IonContent>
  </IonModal>
</template>
