import countries from '../../shared/countries.json';
import type { components } from './api-types.ts';
import type { ApiClient } from './auth-session.ts';

// The list of clubs on the server (#229): searching, making a new one, and which association a chosen club suggests for
// its row. Both the app and the browser pass their API client in (the browser has no Capacitor).
export type Club = components['schemas']['Club'];
export type ClubCreate = components['schemas']['ClubCreateRequest'];
export type ClubCreateResult = components['schemas']['ClubCreateResult'];

export type ClubApi = {
  search: (q: string) => Promise<Club[] | null>;
  create: (body: ClubCreate) => Promise<ClubCreateResult | null>;
};

export function clubApi(api: ApiClient): ClubApi {
  return {
    search: async (q) => (await api.GET('/api/clubs/', { params: { query: { q } } })).data ?? null,
    create: async (body) => (await api.POST('/api/clubs/', { body })).data ?? null,
  };
}

export const COUNTRIES: string[] = countries.countries;
export const MIN_QUERY = 2;

/** The countries for the choice, by name in the screen's language (Germany first, then the rest). */
export function countryChoices(locale: string): { code: string; name: string }[] {
  const names = new Intl.DisplayNames([locale], { type: 'region' });
  const all = COUNTRIES.map((code) => ({ code, name: names.of(code) ?? code })).sort((a, b) => a.name.localeCompare(b.name, locale));
  const first = all.findIndex((c) => c.code === 'DE');
  return first < 0 ? all : [all[first], ...all.slice(0, first), ...all.slice(first + 1)];
}

/** Where a club is: its town, with the country only when it is not the viewer's (a club abroad). */
export function clubPlace(club: Pick<Club, 'town' | 'country'>, locale: string, home = 'DE'): string {
  return club.country === home ? club.town : `${club.town}, ${new Intl.DisplayNames([locale], { type: 'region' }).of(club.country) ?? club.country}`;
}

/** "BSV Göttingen, Göttingen". */
export const clubLabel = (club: Pick<Club, 'name' | 'town' | 'country'>, locale: string, home = 'DE') => `${club.name}, ${clubPlace(club, locale, home)}`;

/**
 * What a club the archer just chose does to the row's association (decided in #229): the club's association goes in when
 * it has exactly one; with several the archer picks (`choices`), unless the row has one of them already; with none nothing
 * changes. Choosing a club is always the archer changing it themselves, so a single association replaces the row's.
 * Saved only with the form.
 */
export function suggestion(club: Pick<Club, 'associations'>, current: string): { association: string; choices: string[] } {
  const keys = club.associations ?? [];
  if (keys.length === 1) return { association: keys[0], choices: [] };
  if (keys.length > 1 && !keys.includes(current)) return { association: current, choices: keys };
  return { association: current, choices: [] };
}
