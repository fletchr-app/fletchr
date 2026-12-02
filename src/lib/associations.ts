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

export type AffiliationRow = { association: string; licence_number: string };

/** Rows as they are sent: trimmed, rows without an association left out. */
export function cleanRows(rows: AffiliationRow[]): AffiliationRow[] {
  return rows.filter((r) => r.association).map((r) => ({ association: r.association, licence_number: r.licence_number.trim() }));
}

/** Keys that are in more than one row (the server refuses those). */
export function doubled(rows: AffiliationRow[]): string[] {
  const seen = new Set<string>();
  const twice = new Set<string>();
  for (const r of rows) if (r.association) (seen.has(r.association) ? twice : seen).add(r.association);
  return [...twice];
}
