import type { ArcherClass } from './archer-class.ts';
import { cleanRows, doubled, type AffiliationRow, type SentRow } from './associations.ts';
import { drawLengthField, parseDrawLength, type Units } from './units.ts';

// The details for competitions (#228) between the server's shape and the form's: the draw length is stored in inches and
// typed in the profile's units; each row remembers its association as loaded, for the hint when it changes, and the
// associations of a chosen club still to pick from (#229).
export type Gender = '' | 'male' | 'female';
export type Details = { affiliations: AffiliationRow[]; bow_types: string[]; gender: Gender; draw_length: string | null; archer_class?: ArcherClass | null };
export type EditRow = AffiliationRow & { was?: string; choices?: string[] };
export type DetailsForm = { affiliations: EditRow[]; bow_types: string[]; gender: Gender; drawLength: string };

export const emptyForm = (): DetailsForm => ({ affiliations: [], bow_types: [], gender: '', drawLength: '' });

export function toForm(d: Details, units: Units): DetailsForm {
  return {
    affiliations: d.affiliations.map((r) => ({ association: r.association, club: r.club ? { ...r.club } : null, licence_number: r.licence_number ?? '', was: r.association })),
    bow_types: [...d.bow_types],
    gender: d.gender,
    drawLength: drawLengthField(d.draw_length, units),
  };
}

/** What is sent, or a message key when the form cannot be sent. */
export type DetailsBody = { affiliations: SentRow[]; bow_types: string[]; gender: Gender; draw_length: string | null };

export function toBody(f: DetailsForm, units: Units): { body: DetailsBody } | { problem: string } {
  const drawLength = parseDrawLength(f.drawLength, units);
  if (Number.isNaN(drawLength)) return { problem: 'competition.drawLengthInvalid' };
  if (doubled(f.affiliations).length) return { problem: 'competition.doubled' };
  return {
    body: {
      affiliations: cleanRows(f.affiliations),
      bow_types: f.bow_types,
      gender: f.gender,
      draw_length: drawLength === null ? null : drawLength.toFixed(2),
    },
  };
}

/** The bow types of the archer's active bows, in the order of the choice, as a first suggestion while nothing is chosen. */
export function suggestedBowTypes(bows: { type: string; is_active?: boolean }[]): string[] {
  const order = ['recurve', 'compound', 'barebow', 'longbow', 'traditional'];
  const active = new Set(bows.filter((b) => b.is_active !== false).map((b) => b.type));
  return order.filter((t) => active.has(t));
}
