import { ref, shallowRef } from 'vue'

import { useAuth } from '@/composables/useAuth'
import type { HeldBadge } from '@/lib/badges'

// The badge a tapped notification is about (#234), celebrated once in BadgeSheet. Nothing is kept: a notification is tapped once.
const { api, userId } = useAuth()
const badge = shallowRef<HeldBadge | null>(null)
const open = ref(false)

/** Without a connection, or when the badge was taken back meanwhile, the profile opens without it. */
async function celebrate(id: number) {
  const me = userId.value
  if (me === null) return
  try {
    const { data } = await api.GET('/api/people/{user_id}/', { params: { path: { user_id: Number(me) } } })
    const held = data?.badges?.find((b) => b.id === id)
    if (!held || userId.value !== me) return
    badge.value = held
    open.value = true
  } catch {
    // Offline.
  }
}

export function useBadgeCelebration() {
  return { badge, open, celebrate }
}
