import { computed, shallowRef } from 'vue'

import type { components } from '@/lib/api-types'
import { currentLanguage } from '@/i18n'
import { WebSession } from '@/lib/web-session'

type Team = components['schemas']['Team']
type Me = components['schemas']['Me']

// One session for the tab. The access token lives in memory only; a reload gets a new one from the cookie.
const session = new WebSession(window.location.origin, currentLanguage)
const state = shallowRef(session.state)
session.subscribe(() => (state.value = session.state))

const me = shallowRef<Me | null>(null)
const teams = shallowRef<Team[] | null>(null)
let started: Promise<void> | null = null

/** Who is signed in and which teams they coach; cleared on sign-out. */
async function loadAccount() {
  const [mine, all] = await Promise.all([session.api.GET('/api/me/'), session.api.GET('/api/teams/')])
  me.value = mine.data ?? null
  teams.value = all.data ?? null
}

session.subscribe(() => {
  if (!session.state.signedIn) {
    me.value = null
    teams.value = null
  }
})

/** Resolves once we know whether the cookie signs us in (and, if so, who we are). */
function ready(): Promise<void> {
  started ??= session.start().then(async () => {
    if (session.state.signedIn) await loadAccount().catch(() => {})
  })
  return started
}

async function signIn(email: string, password: string): Promise<unknown | null> {
  const error = await session.signIn(email.trim(), password)
  if (error === null) await loadAccount().catch(() => {})
  return error
}

async function signInWithGoogle(idToken: string, nonce: string): Promise<unknown | null> {
  const error = await session.signInWithGoogle(idToken, nonce)
  if (error === null) await loadAccount().catch(() => {})
  return error
}

export function useWebAuth() {
  return {
    api: session.api,
    ready,
    signIn,
    signInWithGoogle,
    signOut: () => session.signOut(),
    signedIn: computed(() => state.value.signedIn),
    me,
    /** The teams in which you are a coach or an admin: only those are offered here. */
    coachedTeams: computed(() => teams.value?.filter((t) => t.my_role === 'coach' || t.my_role === 'admin') ?? null),
    reloadAccount: loadAccount,
  }
}
