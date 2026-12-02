import type { components } from '@/lib/api-types'
import { isUnits, type Units } from '@/lib/units'

/** The units of the coach's own profile, as the app uses them; metric until the profile is read. */
export const unitsOf = (me: components['schemas']['Me'] | null): Units => (isUnits(me?.profile.units) ? me.profile.units : 'metric')
