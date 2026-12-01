import { computed, effectScope, shallowRef, watch } from 'vue';

import { addBeforeSignOut, useAuth } from '@/composables/useAuth';
import { useKeyedStore } from '@/composables/useKeyedStore';
import { useLog } from '@/composables/useLog';
import { useOnReconnect } from '@/composables/useOnReconnect';
import { type Achievement, bySession, fresh, type Progress } from '@/lib/achievements';
import { dataStore } from '@/lib/local-store';
import { storeKey } from '@/lib/store-owner';

// Your own achievements (specs/design/achievements.md): the server's list and progress, kept on the phone so the profile and
// the cards show them offline, and which ones were announced already. The server awards them when a session's results arrive,
// so the list is read again once the uploads are done; what is new since the last list is announced (`pending`), but not
// while a session of yours is still open, so a hint never gets in the way of shooting. Removed on sign-out.
type Saved = { list: Achievement[]; progress: Progress | null; seen: string[] | null };
const EMPTY: Saved = { list: [], progress: null, seen: null };
const SETTLE_MS = 1500;

const { api, storeOwner, status } = useAuth();
const log = useLog();

const storageKey = computed(() => (storeOwner.value?.kind === 'account' ? storeKey('achievements', storeOwner.value) : null));
const state = shallowRef<Saved>(EMPTY);

const keyed = effectScope(true).run(() =>
  useKeyedStore<Saved>({ key: storageKey, empty: EMPTY, read: () => state.value, apply: (value) => (state.value = { ...EMPTY, ...value }), changes: state, resetOnKeyChange: true }),
)!;

let reading = false;
async function refresh() {
  if (reading || !keyed.loaded.value || status.value !== 'signedIn') return;
  reading = true;
  try {
    const { data } = await api.GET('/api/me/achievements/');
    if (!data) return;
    const seen = state.value.seen ?? data.achievements.map((a) => a.key); // the first list is old news
    state.value = { list: data.achievements, progress: data.progress, seen };
  } catch {
    // Offline: the copy stays.
  } finally {
    reading = false;
  }
}

const shooting = computed(() => log.sessions.value.some((s) => !s.owner && !s.ended_at && !s.gone));
const pending = computed(() => (shooting.value ? [] : fresh(state.value.list, state.value.seen)));

/** The announcement was shown: what is in the list now counts as seen. */
function dismiss() {
  state.value = { ...state.value, seen: [...new Set([...(state.value.seen ?? []), ...state.value.list.map((a) => a.key)])] };
}

async function remove() {
  const key = storageKey.value;
  keyed.hold();
  state.value = EMPTY;
  if (key) await dataStore.remove(key).catch(() => {});
}

effectScope(true).run(() => {
  watch([keyed.loaded, status], () => void refresh(), { immediate: true });
  // After the last waiting upload went out (an end, a session): the server has awarded by then.
  let timer: ReturnType<typeof setTimeout> | undefined;
  watch(log.waiting, (count, before) => {
    clearTimeout(timer);
    if (count === 0 && (before ?? 0) > 0) timer = setTimeout(() => void refresh(), SETTLE_MS);
  });
  useOnReconnect(() => void refresh());
  addBeforeSignOut(remove);
  log.onAccountDeleted(() => void remove());
});

export function useAchievements() {
  return {
    list: computed(() => state.value.list),
    progress: computed(() => state.value.progress),
    bySession: computed(() => bySession(state.value.list)),
    pending,
    dismiss,
    refresh,
  };
}
