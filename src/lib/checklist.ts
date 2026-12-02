// Checklists a team's coaches tick off for an archer (specs/design/checklists-and-badges.md, #178). No Vue.
import type { components } from './api-types.ts';

export type Checklist = components['schemas']['Checklist'];
export type ChecklistTemplate = components['schemas']['ChecklistTemplate'];
export type ChecklistDocument = components['schemas']['ChecklistDocument'];
export type ChecklistSection = components['schemas']['ChecklistSectionView'];
export type ChecklistItem = components['schemas']['ChecklistItemView'];
export type ChecklistEntry = components['schemas']['ChecklistEntry'];
export type ItemKind = ChecklistItem['kind'];
export type ProfileField = NonNullable<ChecklistItem['field']>;
/** A checklist that ships with Fletchr (#202): the editor starts from it, its sections and items have no keys yet. */
export type ChecklistStarter = components['schemas']['ChecklistStarter'];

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

export function toEditor(sections: (ChecklistSection | ChecklistStarter['sections'][number])[]): EditorSection[] {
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

/** A template in the editor: `id` is null for a new one. */
/** `badge`: the team's badge offered when a list is complete (#194), or null. */
export type TemplateDraft = { id: number | null; name: string; description: string; badge: number | null; sections: EditorSection[] };

export const draftOf = (template?: Pick<ChecklistTemplate, 'id' | 'name' | 'description' | 'sections'> & { badge?: number | null }): TemplateDraft =>
  template
    ? { id: template.id, name: template.name, description: template.description ?? '', badge: template.badge ?? null, sections: toEditor(template.sections) }
    : { id: null, name: '', description: '', badge: null, sections: [newSection()] };

/** A new template that starts from a checklist Fletchr ships: saving makes it the team's own. */
export const draftOfStarter = (starter: ChecklistStarter): TemplateDraft => ({ id: null, name: starter.name, description: starter.description, badge: null, sections: toEditor(starter.sections) });

/** What saving would send, as text: equal texts mean nothing to save (an empty row added by mistake is no change). */
export const draftSignature = (d: TemplateDraft) => JSON.stringify([d.name.trim(), d.description.trim(), d.badge, fromEditor(d.sections)]);

/** The template body for the server. */
export const draftBody = (d: TemplateDraft) => ({ name: d.name, description: d.description, badge: d.badge, sections: fromEditor(d.sections) });

/** Who a list can be assigned to: archers, and coaches who also shoot (the server's rule, `note_teams`). */
export const canHaveLists = (m: { role: string; also_shoots?: boolean }) => m.role === 'archer' || !!m.also_shoots;

/** The archers who have a list of this template that is not finished. */
export function openListArchers(lists: Pick<Checklist, 'archer' | 'template' | 'finished_at'>[], template: number): Set<number> {
  return new Set(lists.filter((l) => l.template === template && !l.finished_at).map((l) => l.archer));
}

/** How many lists were assigned from each template. */
export function listCounts(lists: Pick<Checklist, 'template'>[]): Map<number, number> {
  const counts = new Map<number, number>();
  for (const l of lists) if (l.template != null) counts.set(l.template, (counts.get(l.template) ?? 0) + 1);
  return counts;
}

/**
 * Runs `one` for each target, one after the other, and reports the progress. Answers the targets that failed (an error
 * answer or no connection), so they can be tried again.
 */
export async function eachInTurn<T>(targets: T[], one: (target: T) => Promise<boolean>, progress?: (done: number) => void): Promise<T[]> {
  const failed: T[] = [];
  let done = 0;
  for (const target of targets) {
    const ok = await one(target).catch(() => false);
    if (!ok) failed.push(target);
    progress?.(++done);
  }
  return failed;
}

/** The sections of a template with the number of items in each, for a grouped table head. */
export const sectionSpans = (sections: Pick<ChecklistSection, 'key' | 'title' | 'items'>[]) =>
  sections.filter((s) => (s.items?.length ?? 0) > 0).map((s) => ({ key: s.key, title: s.title, span: s.items!.length }));

export const itemCount = (sections: { items?: unknown[] }[]) => sections.reduce((n, s) => n + (s.items?.length ?? 0), 0);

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

/** The size of a PDF in MB with one decimal, at least 0.1. */
export const megabytes = (bytes: number): number => Math.max(0.1, Math.round(bytes / 104857.6) / 10);

/** A file name for the PDF on the phone: the name as uploaded without characters a file name cannot have, ending in .pdf. */
export function pdfFileName(name: string): string {
  const base = name
    .replace(/\.pdf$/i, '')
    .replace(/[\\/:*?"<>|\u0000-\u001f]+/g, '_')
    .trim()
    .slice(0, 100);
  return `${base && !/^\.+$/.test(base) ? base : 'checklist'}.pdf`;
}
