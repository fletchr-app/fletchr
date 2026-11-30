// Checklists a team's coaches tick off for an archer (specs/design/checklists-and-badges.md, #178). No Vue.
import type { components } from './api-types.ts';

export type Checklist = components['schemas']['Checklist'];
export type ChecklistTemplate = components['schemas']['ChecklistTemplate'];
export type ChecklistSection = components['schemas']['ChecklistSectionView'];
export type ChecklistItem = components['schemas']['ChecklistItemView'];
export type ChecklistEntry = components['schemas']['ChecklistEntry'];
export type ItemKind = ChecklistItem['kind'];
export type ProfileField = NonNullable<ChecklistItem['field']>;

export const KINDS: ItemKind[] = ['tick', 'choice', 'value'];
export const PROFILE_FIELDS: ProfileField[] = ['dominant_eye', 'dominant_hand'];

/** Answered or ticked: what counts towards the progress. */
export const isAnswered = (entry: Pick<ChecklistEntry, 'done' | 'value'> | undefined) => !!entry && (entry.done || !!entry.value);

/** The answers of a list by item key. */
export function entriesByItem(list: Pick<Checklist, 'entries'>): Map<string, ChecklistEntry> {
  return new Map(list.entries.map((e) => [e.item, e]));
}

/** "7/30" for a list. */
export const progressOf = (list: Pick<Checklist, 'done' | 'total'>) => ({ done: list.done, total: list.total, complete: list.total > 0 && list.done >= list.total });

// The template editor works on plain rows; `options` is one line of text, comma separated, so it can be typed in one field.
// The kind `profile` stands for a choice that is a profile field (the field is then chosen).
export type EditorItem = { key?: string; title: string; description: string; kind: ItemKind | 'profile'; options: string; field: ProfileField };
export type EditorSection = { key?: string; title: string; text: string; items: EditorItem[] };

export const newItem = (): EditorItem => ({ title: '', description: '', kind: 'tick', options: '', field: 'dominant_eye' });
export const newSection = (): EditorSection => ({ title: '', text: '', items: [newItem()] });

export function toEditor(sections: ChecklistSection[]): EditorSection[] {
  return sections.map((s) => ({
    key: s.key,
    title: s.title,
    text: s.text ?? '',
    items: (s.items ?? []).map((i) => ({
      key: i.key,
      title: i.title,
      description: i.description ?? '',
      kind: i.field ? 'profile' : i.kind,
      options: i.field ? '' : (i.options ?? []).join(', '),
      field: i.field ?? 'dominant_eye',
    })),
  }));
}

/** What the server takes. Items and sections without a title are left out, so an empty row added by mistake does no harm. */
export function fromEditor(sections: EditorSection[]) {
  return sections
    .filter((s) => s.title.trim())
    .map((s) => ({
      ...(s.key ? { key: s.key } : {}),
      title: s.title.trim(),
      text: s.text.trim(),
      items: s.items
        .filter((i) => i.title.trim())
        .map((i) => ({
          ...(i.key ? { key: i.key } : {}),
          title: i.title.trim(),
          description: i.description.trim(),
          ...(i.kind === 'profile'
            ? { kind: 'choice' as const, field: i.field }
            : {
                kind: i.kind,
                options: i.kind === 'choice' ? i.options.split(',').map((o) => o.trim()).filter(Boolean) : [],
              }),
        })),
    }));
}

export const itemCount = (sections: Pick<ChecklistSection, 'items'>[]) => sections.reduce((n, s) => n + (s.items?.length ?? 0), 0);

/** Moves an element of a list to another place (for the up and down buttons). */
export function moved<T>(list: T[], from: number, to: number): T[] {
  if (to < 0 || to >= list.length) return list;
  const next = [...list];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item!);
  return next;
}

/** The grid of a team: one row per archer (their newest list of the template), one column per item. */
export function gridOf(lists: Checklist[]) {
  const newest = new Map<number, Checklist>();
  for (const l of lists) {
    const seen = newest.get(l.archer);
    if (!seen || l.created_at > seen.created_at) newest.set(l.archer, l);
  }
  return [...newest.values()]
    .sort((a, b) => a.archer_name.localeCompare(b.archer_name))
    .map((l) => ({ list: l, answers: entriesByItem(l) }));
}
