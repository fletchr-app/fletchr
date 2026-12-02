import { t } from '@/i18n'
import type { components } from '@/lib/api-types'
import { errorMessage } from '@/lib/errors'
import { type AgendaItem, itemKey } from '@/lib/schedule'
import { newId } from '@/lib/uuid'

import { useWebAuth } from './useWebAuth'

export type EventChanges = Partial<Pick<components['schemas']['EventWriteRequest'], 'kind' | 'name' | 'start' | 'end' | 'location' | 'time_zone' | 'cancelled'>>
export type SlotValues = Omit<components['schemas']['SlotRequest'], 'team'>
export type Outcome<T> = { ok: true; data: T } | { ok: false; message: string; status: number }

/** The browser's writes to the schedule of a team, as the app's `useSchedule` without the phone's caches. A refusal (409) comes
 * with the server's words, e.g. why a training cannot be cancelled. */
async function run<T>(call: () => Promise<{ data?: T; error?: unknown; response: Response }>): Promise<Outcome<T>> {
  try {
    const { data, error, response } = await call()
    if (response.ok) return { ok: true, data: data as T }
    const detail = (error as { detail?: string } | undefined)?.detail
    return { ok: false, message: detail ?? errorMessage(error), status: response.status }
  } catch {
    return { ok: false, message: t('common.serverNotReachable'), status: 0 }
  }
}

export function scheduleApi() {
  const { api } = useWebAuth()
  return {
    /** Make a training a row (the occurrence of a slot) and change it: cancel, move, rename. */
    putEvent: (item: AgendaItem, changes: EventChanges = {}) =>
      run(() => api.PUT('/api/events/{event_id}/', { params: { path: { event_id: item.id } }, body: { ...itemKey(item), ...changes } })),
    /** A one-off in the browser's time zone: a competition, an extra training or a camp. */
    addEvent: (team: number, values: Required<Pick<EventChanges, 'kind' | 'start' | 'end'>> & EventChanges) =>
      run(() =>
        api.PUT('/api/events/{event_id}/', {
          params: { path: { event_id: newId() } },
          body: { team, time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone, ...values },
        }),
      ),
    deleteEvent: (id: string) => run(() => api.DELETE('/api/events/{event_id}/', { params: { path: { event_id: id } } })),
    /** Create (`id` null) or change a slot. A 409 says the times can no longer change in place. */
    putSlot: (team: number, id: string | null, values: Partial<SlotValues>) =>
      run(() => api.PUT('/api/slots/{slot_id}/', { params: { path: { slot_id: id ?? newId() } }, body: { team, ...values } as components['schemas']['SlotRequest'] })),
    deleteSlot: (id: string) => run(() => api.DELETE('/api/slots/{slot_id}/', { params: { path: { slot_id: id } } })),
  }
}
