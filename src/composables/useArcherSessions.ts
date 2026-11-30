import { computed } from 'vue'

import { useAuth } from '@/composables/useAuth'
import { useLog } from '@/composables/useLog'
import { useRemote } from '@/composables/useRemote'
import { sessionRows } from '@/lib/session-rows'

const REFRESH_MS = 10000

/**
 * The sessions of one archer, newest first: those a coach logged on this device (editable), then those the server has.
 * `allowed` (the profile page: only for their coach) keeps it from asking until it says yes; it is checked on each poll.
 */
export function useArcherSessions(archerId: number, allowed: () => boolean = () => true) {
  const { api } = useAuth()
  const { sessions: local, goneSessions } = useLog()
  const live = computed(allowed)
  const sessions = useRemote(async () => (live.value ? ((await api.GET('/api/sessions/', { params: { query: { owner: archerId } } })).data ?? null) : null), {
    pollMs: REFRESH_MS,
    keepPolling: () => live.value,
    watch: [live],
  })
  const events = useRemote(async () => (live.value ? ((await api.GET('/api/events/mine/', { params: { query: { archer: archerId } } })).data ?? null) : null), {
    pollMs: REFRESH_MS,
    keepPolling: () => live.value,
    watch: [live],
  })
  const rows = computed(() => (live.value ? sessionRows(local.value.filter((s) => s.owner === archerId), sessions.data.value ?? [], goneSessions.value, events.data.value ?? [], archerId) : []))
  return { rows, error: sessions.error, loading: sessions.loading }
}
