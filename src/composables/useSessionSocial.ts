import { computed, ref } from 'vue';

import { useAuth } from '@/composables/useAuth';
import { useRemote } from '@/composables/useRemote';
import type { SessionRow } from '@/lib/session-rows';
import { type Social, socialById, toggledThumb, withSocial } from '@/lib/social';

/**
 * Thumbs up and comments for a list of cards (the feed, the list of your sessions). Your own sessions get theirs from
 * `/api/me/social/` (the phone has the sessions, not what others did with them); a thumb given on the card shows at once and
 * goes back if the server says no (offline, or a session not sent yet). Without an account the rows stay as they are.
 */
export function useSessionSocial() {
  const { api, isLocal } = useAuth();
  const own = useRemote(async () => (isLocal.value ? [] : ((await api.GET('/api/me/social/')).data ?? null)), { watch: [isLocal] });
  const changed = ref<Record<string, Social>>({});
  const ownById = computed(() => socialById(own.data.value ?? []));

  function apply(rows: SessionRow[]): SessionRow[] {
    return isLocal.value ? rows : withSocial(rows, ownById.value, changed.value);
  }

  async function thumb(row: SessionRow) {
    const before = row.social;
    if (!before) return;
    const next = toggledThumb(before);
    changed.value = { ...changed.value, [row.id]: next };
    const path = { params: { path: { session_id: row.id } } };
    try {
      const { data } = await (next.mine ? api.PUT('/api/sessions/{session_id}/thumb/', path) : api.DELETE('/api/sessions/{session_id}/thumb/', path));
      if (!data) throw new Error('refused');
      changed.value = { ...changed.value, [row.id]: { ...next, ...data } };
    } catch {
      changed.value = { ...changed.value, [row.id]: before };
    }
  }

  /** Fresh counts from the server replace what was changed on this screen. */
  function reload() {
    changed.value = {};
    own.reload();
  }

  return { apply, thumb, reload };
}
