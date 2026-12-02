import { computed, effectScope, ref, shallowRef, watch } from 'vue';

import { addBeforeSignOut, useAuth } from '@/composables/useAuth';
import { useKeyedStore } from '@/composables/useKeyedStore';
import { useLog } from '@/composables/useLog';
import { useOnReconnect } from '@/composables/useOnReconnect';
import { t } from '@/i18n';
import type { ChecklistTemplate } from '@/lib/checklist';
import { keepChecklistPdfs, openChecklistPdf, type PdfDocument } from '@/lib/checklist-pdf';
import { type ChecklistAction, type ChecklistsState, type ChecklistWrite, EMPTY_CHECKLISTS, type NewChecklistWrite, reduceChecklists, shownList, shownListsOf } from '@/lib/checklist-store';
import { drainChecklists, pullChecklists, sendChecklistWrite } from '@/lib/checklist-sync';
import { dataStore } from '@/lib/local-store';
import { storeKey } from '@/lib/store-owner';
import { newId } from '@/lib/uuid';

// The checklists on the phone, so a coach can tick at the range without reception (specs/design/checklists-and-badges.md):
// the lists you may read, the templates of the teams you coach, and the writes still on their way. Writes go up one by one,
// oldest first, each safe to repeat. Removed on sign-out (writes still waiting stay until they are sent or given up).
const RETRY_INTERVAL_MS = 20_000;

const { api, storeOwner, status, userId, isLocal } = useAuth();
const log = useLog();

const storageKey = computed(() => (storeOwner.value?.kind === 'account' ? storeKey('checklists', storeOwner.value) : null));
const state = shallowRef<ChecklistsState>(EMPTY_CHECKLISTS);
let current: ChecklistsState = EMPTY_CHECKLISTS;
let flushing: Promise<void> | null = null;
let pulling = false;
/** The first pull of a run asks for every list, so lists you lost access to meanwhile leave the phone. */
let fullPullDone = false;
/** True when the last thing a screen asked for came from the phone because the server could not be reached. */
const offline = ref(false);

function dispatch(action: ChecklistAction) {
  current = reduceChecklists(current, action);
  state.value = current;
}

const keyed = effectScope(true).run(() =>
  useKeyedStore<ChecklistsState>({
    key: storageKey,
    empty: EMPTY_CHECKLISTS,
    read: () => state.value,
    apply: (value) => dispatch({ type: 'load', state: value }),
    changes: state,
    resetOnKeyChange: true,
  }),
)!;
const { loaded } = keyed;

const me = computed(() => Number(userId.value));
const writes = computed(() => (loaded.value && !isLocal.value ? state.value.writes : []));
const waiting = computed(() => writes.value.filter((w) => !w.error).length);
const failed = computed(() => writes.value.filter((w) => w.error));

function flush(): Promise<void> {
  if (flushing) return flushing;
  if (!loaded.value || status.value !== 'signedIn') return Promise.resolve();
  flushing = (async () => {
    try {
      await drainChecklists(() => current, dispatch, async (w) => {
        const result = await sendChecklistWrite(api, w);
        if (result.kind !== 'retry') offline.value = false;
        return result;
      });
    } finally {
      flushing = null;
    }
  })();
  return flushing;
}

async function pull() {
  if (pulling || !loaded.value || status.value !== 'signedIn') return;
  pulling = true;
  try {
    const result = await pullChecklists(api, fullPullDone ? current.lastPull : undefined);
    if (result) {
      fullPullDone = true;
      offline.value = false;
      dispatch({ type: 'pulled', ...result });
      void keepChecklistPdfs(pdfIds(current));
    }
  } finally {
    pulling = false;
  }
}

/** The lists of an archer, fetched again from the server; one the server no longer lists leaves the phone. */
async function refreshArcher(archer: number) {
  try {
    const { data } = await api.GET('/api/checklists/', { params: { query: { archer } } });
    if (data) {
      offline.value = false;
      dispatch({ type: 'saved', lists: data, archer });
    }
  } catch {
    offline.value = true;
  }
}

/** One list, fetched again from the server; one it no longer has leaves the phone. */
async function refreshList(uid: string) {
  try {
    const { data, response } = await api.GET('/api/checklists/{uid}/', { params: { path: { uid } } });
    offline.value = response.status >= 500;
    if (data) dispatch({ type: 'saved', lists: [data] });
    else if (response.status === 404) dispatch({ type: 'forget', uid });
  } catch {
    offline.value = true;
  }
}

/** Save a write on the phone and send it when it can be. */
function write(w: NewChecklistWrite) {
  dispatch({ type: 'write', write: { ...w, id: newId(), at: new Date().toISOString() } as ChecklistWrite });
  void flush();
}

/** Assign a template to an archer: the list exists on the phone at once and goes up with the next writes. */
function assign(template: ChecklistTemplate, archer: number, archerName: string): string {
  const uid = newId();
  write({ kind: 'assign', uid, archer, archer_name: archerName, template });
  return uid;
}

/** The PDFs the lists and templates on the phone point to. */
const pdfIds = (s: ChecklistsState) => [...s.lists, ...s.templates].flatMap((x) => (x.pdf ? [x.pdf.id] : []));

/** Open a list's or a template's PDF in the phone's viewer, fetched once and kept. Answers an error text, or null. */
async function openPdf(doc: PdfDocument): Promise<string | null> {
  const result = await openChecklistPdf(doc, async () => {
    const { data } = await api.GET('/api/checklist-documents/{document_id}/file/', { params: { path: { document_id: doc.id } }, parseAs: 'blob' });
    return (data as Blob | undefined) ?? null;
  });
  return result === 'opened' ? null : t(result === 'offline' ? 'checklist.pdfOffline' : 'checklist.pdfFailed');
}

/** Forget the copy on the phone, file included; writes still waiting stay. */
async function remove() {
  const key = storageKey.value;
  const kept = current.writes;
  void keepChecklistPdfs(null);
  if (kept.length > 0) return dispatch({ type: 'load', state: { ...EMPTY_CHECKLISTS, writes: kept } });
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

export function useChecklists() {
  return {
    loaded,
    offline,
    waiting,
    failed,
    templates: computed(() => state.value.templates),
    list: (uid: string) => computed(() => shownList(state.value, uid, me.value)),
    listsOf: (archer: number) => computed(() => shownListsOf(state.value, archer, me.value)),
    refreshList,
    refreshArcher,
    openPdf,
    pull,
    assign,
    tick: (uid: string, item: string, done: boolean, value: string) => write({ kind: 'entry', uid, item, done, value }),
    note: (uid: string, section: string, remarks: string, work_on: string) => write({ kind: 'note', uid, section, remarks, work_on }),
    finish: (uid: string, finished: boolean) => write({ kind: 'finish', uid, finished }),
    forget: (uid: string) => dispatch({ type: 'forget', uid }),
    retryFailed: () => (dispatch({ type: 'retryFailed' }), void flush()),
    discardFailed: () => dispatch({ type: 'discardFailed' }),
  };
}
