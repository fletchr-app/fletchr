import { computed, onScopeDispose, reactive, ref, watch } from 'vue'

import { useAchievements } from '@/composables/useAchievements'
import { useArcherSessions } from '@/composables/useArcherSessions'
import { useAuth } from '@/composables/useAuth'
import { useEquipment } from '@/composables/useEquipment'
import { useEvaluationLibrary } from '@/composables/useEvaluationLibrary'
import { useLog } from '@/composables/useLog'
import { useMedia } from '@/composables/useMedia'
import { useMediaLibrary } from '@/composables/useMediaLibrary'
import { useScheduleCache } from '@/composables/useScheduleCache'
import { useNoteLibrary } from '@/composables/useNoteLibrary'
import { useRemote } from '@/composables/useRemote'
import { useTeams } from '@/composables/useTeams'
import { useTrainingVisibility } from '@/composables/useTrainingVisibility'
import { useUnits } from '@/composables/useUnits'
import { t } from '@/i18n'
import type { components } from '@/lib/api-types'
import { type ListGroup, profileList, type Progress } from '@/lib/achievements'
import type { Details } from '@/lib/archer-details'
import type { RowClub } from '@/lib/associations'
import type { HeldBadge } from '@/lib/badges'
import { loadThumbnail } from '@/lib/media-files'
import { type GearItem, ageOn, currentGear, latestTiles, timeZone, type Tile } from '@/lib/profile'
import { localStore } from '@/lib/local-store'
import { feedRow } from '@/lib/feed'
import { sessionRows, type SessionRow } from '@/lib/session-rows'
import { computeStats, fromLog, type StatsResult } from '@/lib/stats'
import { storeKey } from '@/lib/store-owner'
import { drawLengthField, drawLengthUnit } from '@/lib/units'

type Archer = components['schemas']['Archer']
type Evaluation = components['schemas']['Evaluation']
type Team = components['schemas']['Team']

const REFRESH_MS = 10000
const TILES = 6

export type ProfileNote = { created_at: string; body: string; author_name?: string }

type PersonAnswer = components['schemas']['PersonProfile']

/** Where you stand with someone else, for the friend buttons; null on your own profile. */
export type ProfileFriend = {
  state: PersonAnswer['state']
  request: number | null
  canAsk: boolean
  /** You blocked them (seen only inside a shared team) and whether you may (specs/design/blocking.md). */
  blocked: boolean
  canBlock: boolean
}

/**
 * Everything the profile component shows (specs/design/one-profile.md). The two sources below fill it: the device first for
 * yourself, the server for anyone else, with only the sections the server allows.
 */
export type ProfileData = {
  own: boolean
  /** You coach them: statistics, evaluations, coach notes, details and the archer menu. Always true for yourself. */
  coach: boolean
  /** Their equipment level reaches you. */
  equipmentShown: boolean
  /** How you stand to them (`team`, `friends`, `coaches`), null for a stranger or yourself. */
  relation: string | null
  friend: ProfileFriend | null
  /** A stranger reads but gives no thumbs up and writes no comments (specs/design/person-profile.md). */
  readOnly: boolean
  /** The profile cannot be opened (404). */
  missing: boolean
  /** The newest session as a card, with thumbs up and comments where they apply. */
  latest: SessionRow | null
  /** Where the arrow to all sessions goes; none when there is only the one. */
  sessionsTo?: string
  /** The archer's id; null for yourself without an account. */
  id: number | null
  name: string
  avatarUrl: string
  avatarAllowed: boolean
  profileLine: string
  consent: string
  managed: boolean
  /** The archer as the server describes them (a coach's view only), for the menu. */
  archer: Archer | null
  /** The details for competitions (#228): for yourself and for their coaches, null for anyone else (the server leaves them out). */
  details: Details | null
  /** Where the details are changed: your own profile, or a profile without an account its coach keeps; none otherwise. */
  detailsTo?: string
  /** The team in which the viewer coaches the archer, for changing their class (#230); none for yourself and anyone else. */
  classTeam?: number
  /** Their clubs (#229), for whoever sees their name; the details hold them too, with association and licence number. */
  clubs: RowClub[]
  sessions: SessionRow[]
  sessionsLoading: boolean
  sessionsError: string | null
  bow?: GearItem
  arrows?: GearItem
  gearLoaded: boolean
  gearError: string | null
  evaluations: Evaluation[] | null
  evaluationsError: string | null
  volume: StatsResult['volume'] | null
  statsError: string | null
  tiles: Tile[]
  tilesLoaded: boolean
  tilesError: string | null
  latestNote: ProfileNote | undefined
  notesLoaded: boolean
  teams: Team[]
  teamsLoaded: boolean
  canEvaluate: boolean
  canNote: boolean
  /** Badges their coaches awarded them (from the server; empty without a connection). */
  badges: HeldBadge[]
  /** Achievements as the profile lists them: your own all with progress (kept on the phone), someone else's those reached. */
  achievements: ListGroup[]
  /** Your own only: where you stand, for the running streak. */
  achievementProgress: Progress | null
  reloadArcher: () => void
  /** Fetch everything that comes from the server again. */
  reload: () => void
}

const side = (v: string | undefined) => (v === 'right' ? t('account.right') : v === 'left' ? t('account.left') : '')
function lineOf(hand: string | undefined, eye: string | undefined, age: number | null | undefined, drawLength?: string | null) {
  const { units } = useUnits()
  const draw = drawLength ? t('archer.drawLengthIs', { value: `${drawLengthField(drawLength, units.value)} ${drawLengthUnit(units.value)}` }) : ''
  return [hand && t('archer.handIs', { side: side(hand) }), eye && t('archer.eyeIs', { side: side(eye) }), draw, age !== null && age !== undefined && t('archer.ageIs', { n: age })]
    .filter(Boolean)
    .join(' · ')
}

/**
 * Anyone but yourself, from the server: first who they are to you (`/api/people/<id>/`), then only the sections that answer
 * allows. A coach of the archer gets everything as before, polled; the last answer is kept on the device so a coach still gets
 * the coach sections without a connection.
 */
export function usePersonProfile(id: number, fallbackName = ''): ProfileData {
  const { api, storeOwner } = useAuth()
  const key = computed(() => (storeOwner.value ? `${storeKey('people', storeOwner.value)}:${id}` : null))
  const missing = ref(false)
  const person = useRemote<PersonAnswer>(async () => {
    try {
      const { data, response } = await api.GET('/api/people/{user_id}/', { params: { path: { user_id: id } } })
      missing.value = response.status === 404
      if (data && key.value) void localStore.set(key.value, JSON.stringify(data)).catch(() => {})
      return data ?? null
    } catch (e) {
      const saved = key.value ? await localStore.get(key.value).catch(() => null) : null
      if (saved) return JSON.parse(saved) as PersonAnswer
      throw e
    }
  })
  const coach = computed(() => !!person.data.value?.coach_view)
  const equipmentShown = computed(() => !!person.data.value?.equipment)
  // A section's load does nothing until the answer allows it, and runs once it does.
  const when = <T>(allowed: () => boolean, load: () => Promise<T | null>, polled = false) =>
    useRemote<T>(async () => (allowed() ? load() : null), { watch: [person.data], ...(polled ? { pollMs: REFRESH_MS, keepPolling: () => allowed() } : {}) })
  const isCoach = () => coach.value
  const seesGear = () => equipmentShown.value

  const info = when(isCoach, async () => (await api.GET('/api/archers/{user_id}/', { params: { path: { user_id: id } } })).data ?? null)
  const sessions = useArcherSessions(id, isCoach)
  const cards = useRemote(async () => (person.data.value ? ((await api.GET('/api/people/{user_id}/sessions/', { params: { path: { user_id: id }, query: { limit: 2 } } })).data ?? null) : null), {
    watch: [person.data],
  })
  const bows = when(seesGear, async () => (await api.GET('/api/bows/', { params: { query: { owner: id } } })).data ?? null)
  const arrowSets = when(seesGear, async () => (await api.GET('/api/arrow-sets/', { params: { query: { owner: id } } })).data ?? null)
  const evaluations = when(isCoach, async () => (await api.GET('/api/evaluations/', { params: { query: { archer: id } } })).data ?? null)
  const stats = when(isCoach, async () => (await api.GET('/api/stats/', { params: { query: { owner: id, tz: timeZone(), weeks: 1 } } })).data ?? null)
  const media = useRemote(async () => (person.data.value ? ((await api.GET('/api/media/', { params: { query: { owner: id } } })).data ?? null) : null), { watch: [person.data] })
  // The teams in which you coach this archer; without a connection from the copy of the rosters.
  const writable = when(isCoach, () => useScheduleCache().writableTeams(id))
  const noteLibrary = useNoteLibrary()
  const notes = when(isCoach, async () => noteLibrary.list({ archer: id }), true)

  const archer = computed(() => info.data.value)
  const underage = computed(() => archer.value?.age !== null && archer.value?.age !== undefined && archer.value.age < 18)
  const gear = computed(() => currentGear((bows.data.value ?? []) as never[], (arrowSets.data.value ?? []) as never[]))
  // The coach's own photo screens take the owner; others only look at the photo.
  const tiles = computed<Tile[]>(() =>
    (media.data.value ?? []).slice(0, TILES).map((m) => ({ id: m.id, kind: m.kind, src: m.thumbnail_url, queued: false, to: `/media/${m.id}?owner=${id}` })),
  )
  const latestNote = computed(() => [...(notes.data.value ?? [])].sort((a, b) => b.created_at.localeCompare(a.created_at))[0])
  const card = computed(() => (cards.data.value?.results ?? []).map(feedRow)[0] ?? null)
  // A coach's newest row may be one logged on this device for the archer (editable, maybe not sent): it wins. When it is the
  // same session as the server's card, the card is shown (it has the ends for the face, and the thumbs and comments), opening
  // where the coach's row opens.
  const latest = computed<SessionRow | null>(() => {
    if (!coach.value) return card.value
    const row = sessions.rows.value[0]
    if (!row) return card.value
    return card.value && card.value.id === row.id ? { ...card.value, to: row.to } : row
  })
  const sessionsTo = computed(() => {
    if (coach.value) return sessions.rows.value.length > 1 ? `/archers/${id}/sessions?name=${encodeURIComponent(archer.value?.name || fallbackName)}` : undefined
    return cards.data.value?.next ? `/archers/${id}/cards` : undefined
  })
  const answer = computed(() => person.data.value)

  return reactive({
    own: false,
    coach,
    equipmentShown,
    relation: computed(() => (answer.value?.relation === 'me' ? null : (answer.value?.relation ?? null))),
    // `?? false`: an answer kept on the device from before blocking existed has neither field.
    friend: computed<ProfileFriend | null>(() => {
      const a = answer.value
      return a ? { state: a.state, request: a.request ?? null, canAsk: a.can_ask, blocked: a.blocked ?? false, canBlock: a.can_block ?? false } : null
    }),
    readOnly: computed(() => !!answer.value && !answer.value.relation),
    missing,
    latest,
    sessionsTo,
    id,
    name: computed(() => archer.value?.name || answer.value?.name || fallbackName),
    avatarUrl: computed(() => archer.value?.avatar_url ?? answer.value?.avatar_url ?? ''),
    avatarAllowed: computed(() => archer.value?.avatar_allowed ?? true),
    profileLine: computed(() => lineOf(archer.value?.dominant_hand, archer.value?.dominant_eye, archer.value?.age, archer.value?.details?.draw_length)),
    consent: computed(() => {
      const a = archer.value
      if (!a || !underage.value) return ''
      return a.video_consent_at
        ? t('consent.given', { who: a.video_consent_by ?? '', date: new Date(a.video_consent_at).toLocaleDateString() })
        : t('consent.missing', { name: a.name })
    }),
    managed: computed(() => !!archer.value?.managed),
    archer,
    details: computed(() => (archer.value?.details as Details | null | undefined) ?? null),
    detailsTo: computed(() => (archer.value?.managed && archer.value.team_id ? `/archers/${id}/details` : undefined)),
    classTeam: computed(() => archer.value?.team_id ?? undefined),
    clubs: computed<RowClub[]>(() => answer.value?.clubs ?? []),
    sessions: computed(() => (coach.value ? sessions.rows.value : card.value ? [card.value] : [])),
    sessionsLoading: computed(() => (coach.value ? sessions.loading.value : cards.loading.value) && !latest.value),
    sessionsError: computed(() => (coach.value ? sessions.error.value : cards.error.value)),
    bow: computed(() => gear.value.bow),
    arrows: computed(() => gear.value.arrows),
    gearLoaded: computed(() => !bows.loading.value && !arrowSets.loading.value),
    gearError: computed(() => bows.error.value || arrowSets.error.value),
    evaluations: evaluations.data,
    evaluationsError: evaluations.error,
    volume: computed(() => stats.data.value?.volume ?? null),
    statsError: stats.error,
    tiles,
    tilesLoaded: computed(() => !!media.data.value),
    tilesError: media.error,
    latestNote,
    notesLoaded: computed(() => !!notes.data.value),
    teams: [] as Team[],
    teamsLoaded: false,
    canEvaluate: computed(() => !!writable.data.value?.length),
    canNote: computed(() => !!writable.data.value?.length),
    badges: computed(() => answer.value?.badges ?? []),
    achievements: computed(() => profileList(answer.value?.achievements ?? [], null)),
    achievementProgress: null,
    reloadArcher: () => {
      person.reload()
      info.reload()
    },
    reload: () => [person, info, cards, bows, arrowSets, evaluations, stats, media, writable, notes].forEach((r) => r.reload()),
  }) as ProfileData
}

/**
 * Yourself, device first: sessions, equipment, photos and the numbers come from the phone, so the page works without a connection
 * and without an account. Only the picture, the profile line, the evaluations, the coach notes and the teams need the server.
 * The screen stays alive across sign-in and sign-out, so everything follows `status` and `userId`.
 */
export function useOwnProfile(): ProfileData {
  const { api, userId, status, isLocal, storeOwner } = useAuth()
  const signedIn = computed(() => status.value === 'signedIn')
  const me = computed(() => (signedIn.value && userId.value !== null ? Number(userId.value) : null))

  // From the server, only with an account; what an earlier account left is not shown.
  const fromServer = <T>(load: (id: number) => Promise<T | null>) => {
    const remote = useRemote<T>(async () => (me.value === null ? null : load(me.value)), { watch: [me] })
    return {
      data: computed(() => (me.value === null ? null : remote.data.value)),
      error: computed(() => (me.value === null ? null : remote.error.value)),
      loading: computed(() => me.value !== null && remote.loading.value),
      reload: remote.reload,
    }
  }

  const noteLibrary = useNoteLibrary()
  const profile = fromServer(async () => (await api.GET('/api/me/')).data ?? null)
  // The server's list, or the copy on the phone without a connection (what is about you and what you wrote).
  const evaluationLibrary = useEvaluationLibrary()
  const evaluations = fromServer(async (id) => await evaluationLibrary.list({ archer: id }))
  const sharedNotes = useRemote(async () => (me.value === null ? [] : ((await noteLibrary.list({ archer: me.value, visibility: 'shared' })) ?? [])), { watch: [me] })
  const remoteSessions = fromServer(async (id) => (await api.GET('/api/sessions/', { params: { query: { owner: id } } })).data ?? null)
  const person = fromServer(async (id) => (await api.GET('/api/people/{user_id}/', { params: { path: { user_id: id } } })).data ?? null)
  const { teams, loaded: teamsLoaded, load: loadTeams } = useTeams()

  // The name is kept on the device, so the title shows it offline.
  const cachedName = ref('')
  const nameKey = computed(() => (storeOwner.value && !isLocal.value ? storeKey('profile', storeOwner.value) : null))
  watch(
    nameKey,
    async (key) => {
      cachedName.value = ''
      if (key) cachedName.value = (await localStore.get(key).catch(() => null)) ?? ''
    },
    { immediate: true },
  )
  const name = computed(() => (me.value === null ? '' : profile.data.value ? profile.data.value.profile.name || profile.data.value.email : cachedName.value))
  watch(profile.data, (loaded) => {
    const key = nameKey.value
    if (loaded && key) void localStore.set(key, loaded.profile.name || loaded.email).catch(() => {})
  })

  // The device.
  const { sessions: logged, goneSessions } = useLog()
  const { visibility: defaultVisibility } = useTrainingVisibility()
  const own = computed(() => logged.value.filter((s) => !s.owner))
  const achievements = useAchievements()
  const rows = computed(() =>
    sessionRows(own.value, remoteSessions.data.value ?? [], goneSessions.value, [], undefined, isLocal.value ? undefined : defaultVisibility.value).map((r) => ({
      ...r,
      achievements: achievements.bySession.value[r.id],
    })),
  )
  const { bows, arrowSets } = useEquipment()
  const gear = computed(() => currentGear(bows.value as never[], arrowSets.value as never[]))
  const volume = computed(() => computeStats(fromLog(own.value).sessions, new Date().toISOString(), timeZone(), 1).volume)

  // Photos: the upload queue (its thumbnails are files on the device), then the list the server gave.
  const media = useMedia()
  const library = useMediaLibrary()
  const queued = computed(() => media.items.value.filter((i) => i.owner === null || i.owner === me.value))
  const previews = ref<Record<string, string>>({})
  const tiles = computed(() =>
    latestTiles(queued.value, library.items.value, (id, isQueued) => (isQueued ? (previews.value[id] ?? '') : (library.thumbnails.value[id] ?? '')), isLocal.value, TILES, me.value ? `?owner=${me.value}` : ''),
  )
  watch(
    () => tiles.value.filter((tile) => tile.queued && previews.value[tile.id] === undefined).map((tile) => tile.id),
    (ids) =>
      ids.forEach((id) => {
        previews.value = { ...previews.value, [id]: '' } // so it is loaded once
        loadThumbnail(id)
          .then((blob) => (previews.value = { ...previews.value, [id]: URL.createObjectURL(blob) }))
          .catch(() => {})
      }),
    { immediate: true },
  )
  onScopeDispose(() => Object.values(previews.value).forEach((url) => url && URL.revokeObjectURL(url)))

  const latestNote = computed(() => [...(sharedNotes.data.value ?? [])].sort((a, b) => b.created_at.localeCompare(a.created_at))[0])

  // The evaluations need a connection; the page says so quietly instead of showing an error.
  const age = computed(() => ageOn(profile.data.value?.profile.date_of_birth, new Date()))

  return reactive({
    own: true,
    coach: true,
    equipmentShown: true,
    relation: null,
    friend: null,
    readOnly: false,
    missing: false,
    latest: computed(() => rows.value[0] ?? null),
    sessionsTo: computed(() => (rows.value.length > 1 ? '/training' : undefined)),
    id: me,
    name,
    avatarUrl: computed(() => profile.data.value?.profile.avatar_url ?? ''),
    avatarAllowed: computed(() => profile.data.value?.profile.avatar_allowed ?? true),
    profileLine: computed(() => lineOf(profile.data.value?.profile.dominant_hand, profile.data.value?.profile.dominant_eye, age.value, profile.data.value?.profile.draw_length)),
    consent: '',
    managed: false,
    archer: null,
    details: computed<Details | null>(() => {
      const p = profile.data.value?.profile
      return p ? { affiliations: (p.affiliations ?? []).map((r) => ({ association: r.association, club: r.club, licence_number: r.licence_number ?? '' })), bow_types: p.bow_types ?? [], gender: (p.gender ?? '') as Details['gender'], draw_length: p.draw_length ?? null, archer_class: p.archer_class ?? null } : null
    }),
    detailsTo: computed(() => (me.value === null ? undefined : '/profile')),
    clubs: computed<RowClub[]>(() => {
      const seen = new Map<number, RowClub>()
      for (const r of profile.data.value?.profile.affiliations ?? []) if (r.club && !seen.has(r.club.id)) seen.set(r.club.id, r.club)
      return [...seen.values()]
    }),
    sessions: rows,
    sessionsLoading: computed(() => remoteSessions.loading.value && rows.value.length === 0),
    sessionsError: computed(() => (rows.value.length ? null : remoteSessions.error.value)),
    bow: computed(() => gear.value.bow),
    arrows: computed(() => gear.value.arrows),
    gearLoaded: true,
    gearError: null,
    evaluations: evaluations.data,
    evaluationsError: evaluations.error,
    volume,
    statsError: null,
    tiles,
    tilesLoaded: true,
    tilesError: null,
    latestNote,
    notesLoaded: computed(() => me.value !== null && !!sharedNotes.data.value),
    teams: computed(() => (me.value === null ? [] : teams.value)),
    teamsLoaded: computed(() => me.value !== null && teamsLoaded.value),
    canEvaluate: false,
    canNote: false,
    badges: computed(() => person.data.value?.badges ?? []),
    achievements: computed(() => (me.value === null ? [] : profileList(achievements.list.value, achievements.progress.value))),
    achievementProgress: computed(() => (me.value === null ? null : achievements.progress.value)),
    reloadArcher: () => profile.reload(),
    reload: () => {
      profile.reload()
      person.reload()
      void achievements.refresh()
      evaluations.reload()
      remoteSessions.reload()
      sharedNotes.reload()
      void loadTeams()
    },
  }) as ProfileData
}
