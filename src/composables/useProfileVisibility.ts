import { ref, watch } from 'vue'

import { useAuth } from '@/composables/useAuth'
import { errorMessage } from '@/lib/errors'
import { isVisibility, type Visibility } from '@/lib/log-model'

// Who sees my name and picture (account only, kept on the server); `everyone` also makes me findable by name, and friends see it
// whatever the choice. `null` until the server has said, and for an older server that does not know the setting: the screen then hides it,
// a saved choice would be lost quietly.
export type ProfileVisibility = 'everyone' | 'team' | 'coaches' | 'me'
export const PROFILE_VISIBILITIES: ProfileVisibility[] = ['everyone', 'team', 'coaches', 'me']

const visibility = ref<ProfileVisibility | null>(null)
// Who sees my bows, arrows and the equipment on my shared sessions; coaches always (specs/design/one-profile.md).
const equipment = ref<Visibility | null>(null)
const error = ref('')
const equipmentError = ref('')
// What I have uploaded and may upload, in bytes (`null` until the server has said, or when it does not tell).
const storage = ref<{ used: number; quota: number } | null>(null)
let started = false

function isProfileVisibility(value: unknown): value is ProfileVisibility {
  return PROFILE_VISIBILITIES.includes(value as ProfileVisibility)
}

export function useProfileVisibility() {
  const { api, status } = useAuth()

  async function sync() {
    try {
      const { data } = await api.GET('/api/me/')
      visibility.value = isProfileVisibility(data?.profile.visibility) ? data.profile.visibility : null
      equipment.value = isVisibility(data?.profile.equipment_visibility) ? data.profile.equipment_visibility : null
      const p = data?.profile
      storage.value = typeof p?.media_quota_bytes === 'number' && typeof p.media_used_bytes === 'number' ? { used: p.media_used_bytes, quota: p.media_quota_bytes } : null
    } catch {
      // Offline: what was read stays.
    }
  }

  /** Needs a connection. Nothing changes when the server refuses. */
  async function save(next: ProfileVisibility) {
    error.value = ''
    try {
      const { data, error: failure } = await api.PATCH('/api/me/', { body: { profile: { visibility: next } } })
      if (data) visibility.value = next
      else error.value = errorMessage(failure)
    } catch {
      error.value = errorMessage(undefined)
    }
  }

  /** Needs a connection. Nothing changes when the server refuses (under 18: at most friends). */
  async function saveEquipment(next: Visibility) {
    equipmentError.value = ''
    try {
      const { data, error: failure } = await api.PATCH('/api/me/', { body: { profile: { equipment_visibility: next } } })
      if (data) equipment.value = next
      else equipmentError.value = errorMessage(failure)
    } catch {
      equipmentError.value = errorMessage(undefined)
    }
  }

  if (!started) {
    started = true
    watch(
      status,
      (s) => {
        if (s === 'signedIn') void sync()
        else {
          visibility.value = null
          equipment.value = null
          storage.value = null
        }
      },
      { immediate: true },
    )
  }

  return { visibility, storage, error, save, equipment, equipmentError, saveEquipment }
}
