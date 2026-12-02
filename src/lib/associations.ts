import catalogue from '../../shared/associations.json';

// The archery associations an archer can belong to (#228), from shared/associations.json, which the server reads too.
export type Association = { key: string; short: string; name: string; umbrella: string };

export const ASSOCIATIONS: Association[] = catalogue.associations;
const BY_KEY = new Map(ASSOCIATIONS.map((a) => [a.key, a]));

export const findAssociation = (key: string): Association | undefined => BY_KEY.get(key);

/** `dsb` (state association not known) and `other` have no name of their own: the screen gives them words. */
export const NEEDS_WORDS = ['dsb', 'other'];

/** The order of the choice: the German state associations by short name, then the umbrellas, then other. */
export function choiceOrder(locale = 'de'): Association[] {
  const states = ASSOCIATIONS.filter((a) => a.key.startsWith('dsb-')).sort((a, b) => a.short.localeCompare(b.short, locale));
  const umbrellas = ['dsb', 'dfbv', 'dbsv', 'wa'].map((k) => BY_KEY.get(k)).filter((a): a is Association => !!a);
  return [...states, ...umbrellas, ...ASSOCIATIONS.filter((a) => a.key === 'other')];
}

/** A club as a row shows it (the server sends more; only these are needed here). */
export type RowClub = { id: number; name: string; town: string; country: string; associations: string[]; confirmed: boolean; mine: boolean };
export type AffiliationRow = { association: string; club: RowClub | null; licence_number: string };
export type SentRow = { association: string; club_id: number | null; licence_number: string };

/** Rows as they are sent: trimmed, rows without an association and without a club left out. */
export function cleanRows(rows: AffiliationRow[]): SentRow[] {
  return rows
    .filter((r) => r.association || r.club)
    .map((r) => ({ association: r.association, club_id: r.club?.id ?? null, licence_number: r.licence_number.trim() }));
}

const rowKey = (r: AffiliationRow) => `${r.association}|${r.club?.id ?? ''}`;

/** Rows that are the same association and club as an earlier one (the server refuses those), by their keys. */
export function doubled(rows: AffiliationRow[]): string[] {
  const seen = new Set<string>();
  const twice = new Set<string>();
  for (const r of rows) if (r.association || r.club) (seen.has(rowKey(r)) ? twice : seen).add(rowKey(r));
  return [...twice];
}
