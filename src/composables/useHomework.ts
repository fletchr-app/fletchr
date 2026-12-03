import { computed, effectScope, onScopeDispose, ref, shallowRef, watch } from 'vue';

import { addBeforeSignOut, useAuth } from '@/composables/useAuth';
import { useKeyedStore } from '@/composables/useKeyedStore';
import { useLog } from '@/composables/useLog';
import { useOnReconnect } from '@/composables/useOnReconnect';
import { useScheduleCache } from '@/composables/useScheduleCache';
import type { Homework } from '@/lib/homework';
import { EMPTY_HOMEWORK, type HomeworkAction, type HomeworkArcher, type HomeworkStore, type HomeworkWrite, type NewHomework, type NewHomeworkWrite, reduceHomework, shownHomework } from '@/lib/homework-store';
import { drainHomework, pullHomework, sendHomeworkWrite } from '@/lib/homework-sync';
import { dataStore } from '@/lib/local-store';
import { dayKey } from '@/lib/schedule';
import { storeKey } from '@/lib/store-owner';
import { newId } from '@/lib/uuid';

// The homework on the phone, so an archer can tick and a coach can give it without reception (specs/design/homework.md). Writes
// go up one by one, oldest first, each safe to repeat. Removed on sign-out (writes still waiting stay until they are sent or
// given up). The same pattern as useChecklists.
const RETRY_INTERVAL_MS = 20_000;

const { api, storeOwner, status, userId, isLocal } = useAuth();
const log = useLog();
const schedule = useScheduleCache();

const storageKey = computed(() => (storeOwner.value?.kind === 'account' ? storeKey('homework', storeOwner.value) : null));
const state = shallowRef<HomeworkStore>(EMPTY_HOMEWORK);
let current: HomeworkStore = EMPTY_HOMEWORK;
let flushing: Promise<void> | null = null;
let pulling = false;
/** The first pull of a run asks for everything, so homework that is old or that you may no longer read leaves the phone. */
let fullPullDone = false;
/** True when the last thing a screen asked for came from the phone because the server could not be reached. */
const offline = ref(false);

function dispatch(action: HomeworkAction) {
  current = reduceHomework(current, action);
  state.value = current;
}

const keyed = effectScope(true).run(() =>
  useKeyedStore<HomeworkStore>({
    key: storageKey,
    empty: EMPTY_HOMEWORK,
    read: () => state.value,
    apply: (value) => dispatch({ type: 'load', state: value }),
    changes: state,
    resetOnKeyChange: true,
  }),
)!;
const { loaded } = keyed;

const me = computed(() => Number(userId.value));
const all = effectScope(true).run(() => computed(() => (isLocal.value ? [] : shownHomework(state.value, me.value))))!;
const writes = computed(() => (loaded.value && !isLocal.value ? state.value.writes : []));
const waiting = computed(() => writes.value.filter((w) => !w.error).length);
const failed = computed(() => writes.value.filter((w) => w.error));

function flush(): Promise<void> {
  if (flushing) return flushing;
  if (!loaded.value || status.value !== 'signedIn') return Promise.resolve();
  flushing = drainHomework(() => current, dispatch, (w) => sendHomeworkWrite(api, w)).finally(() => (flushing = null));
  return flushing;
}

async function pull() {
  if (pulling || !loaded.value || status.value !== 'signedIn') return;
  pulling = true;
  try {
    const result = await pullHomework(api, fullPullDone ? current.lastPull : undefined);
    offline.value = !result;
    if (result) {
      fullPullDone = true;
      dispatch({ type: 'pulled', ...result });
    }
  } finally {
    pulling = false;
  }
}

/** All homework of an archer, however old. */
async function refreshArcher(archer: number) {
  try {
    const { data } = await api.GET('/api/homework/', { params: { query: { archer } } });
    offline.value = !data;
    if (data) dispatch({ type: 'saved', rows: data, archer });
  } catch {
    offline.value = true;
  }
}

/** One archer's homework, fetched again; what the server no longer has leaves the phone. */
async function refresh(uid: string) {
  try {
    const { data, response } = await api.GET('/api/homework/{uid}/', { params: { path: { uid } } });
    offline.value = response.status >= 500;
    if (data) dispatch({ type: 'saved', rows: [data] });
    else if (response.status === 404 || response.status === 410) dispatch({ type: 'forget', uids: [uid] });
  } catch {
    offline.value = true;
  }
}

/** Save a write on the phone and send it when it can be. */
function write(w: NewHomeworkWrite) {
  dispatch({ type: 'write', write: { ...w, id: newId(), at: new Date().toISOString() } as HomeworkWrite });
  void flush();
}

/** Give homework to archers of a team: it is there on the phone at once. */
function give(homework: NewHomework, archers: Omit<HomeworkArcher, 'uid'>[]) {
  write({ kind: 'give', group: newId(), homework, archers: archers.map((a) => ({ ...a, uid: newId() })) });
}

/** Forget the copy on the phone, file included; writes still waiting stay. */
async function remove() {
  const key = storageKey.value;
  const kept = current.writes;
  if (kept.length > 0) return dispatch({ type: 'load', state: { ...EMPTY_HOMEWORK, writes: kept } });
  keyed.hold();
  dispatch({ type: 'reset' });
  offline.value = false;
  if (key) await dataStore.remove(key).catch(() => {});
}

effectScope(true).run(() => {
  watch([loaded, status], () => (void pull(), void flush()), { immediate: true });
  watch(() => state.value.writes, () => void flush());
  let timer: ReturnType<typeof setInterval> | undefined;
  watch(
    waiting,
    (count) => {
      clearInterval(timer);
      timer = count > 0 ? setInterval(() => void flush(), RETRY_INTERVAL_MS) : undefined;
    },
    { immediate: true },
  );
  useOnReconnect(() => (void flush(), void pull()));
  watch(storeOwner, () => (fullPullDone = false));
  addBeforeSignOut(remove);
  log.onAccountDeleted(() => {
    keyed.hold();
    dispatch({ type: 'reset' });
    if (storageKey.value) void dataStore.remove(storageKey.value).catch(() => {});
  });
});

/** Whether you coach the team it was given in, and so may change and withdraw it. */
const coaches = (h: Pick<Homework, 'team'>) => schedule.state.value.teams.some((t) => t.id === h.team && t.my_role !== 'archer');
/** The archer ticks; for an archer without an account the coach does. */
const canTick = (h: Pick<Homework, 'team' | 'archer' | 'archer_managed'>) => h.archer === me.value || (h.archer_managed && coaches(h));

/** The day on this phone (`YYYY-MM-DD`), kept right while a screen stays open past midnight. */
export function useToday() {
  const now = () => dayKey(new Date().toISOString());
  const today = ref(now());
  const timer = setInterval(() => (today.value = now()), 60_000);
  onScopeDispose(() => clearInterval(timer));
  return today;
}

export function useHomework() {
  return {
    all,
    /** Your own, as an archer. */
    mine: computed(() => all.value.filter((h) => h.archer === me.value)),
    coaches,
    canTick,
    offline,
    waiting,
    failed,
    pull,
    refresh,
    refreshArcher,
    give,
    tick: (uid: string, day: string, done: boolean, comment = '') => write({ kind: 'tick', uid, day, done, comment }),
    saved: (rows: HomeworkStore['rows']) => dispatch({ type: 'saved', rows }),
    forget: (uids: string[]) => dispatch({ type: 'forget', uids }),
    retryFailed: () => (dispatch({ type: 'retryFailed' }), void flush()),
    discardFailed: () => dispatch({ type: 'discardFailed' }),
  };
}
