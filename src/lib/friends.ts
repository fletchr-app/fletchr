import type { components } from '@/lib/api-types';

/** A person as the server lists them for friends: name, picture, where you stand (`none`, `friend`, `sent`, `received`). */
export type Person = components['schemas']['Person'];

/** The server searches from this many characters on (`core/friends.py`, `SEARCH_MIN`). */
export const SEARCH_MIN = 2;

export const canSearch = (query: string): boolean => query.trim().length >= SEARCH_MIN;

/** `people` with `changed` put in place of the row with the same id, so a result shows what was just done before the next search. */
export function withPerson(people: Person[], changed: Person): Person[] {
  return people.map((p) => (p.id === changed.id ? changed : p));
}

/** `people` with the person's request gone (declined or taken back): they are back to `none`. */
export function withoutRequest(people: Person[], id: number): Person[] {
  return people.map((p) => (p.id === id ? { ...p, state: 'none', request: null } : p));
}
