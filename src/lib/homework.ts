// Homework a coach gives archers (specs/design/homework.md, #177): what is open, done or overdue, worked out from the ticks and
// the day on the phone. Days are `YYYY-MM-DD`, so they compare as text. No Vue.
import type { components } from './api-types.ts';

export type Homework = components['schemas']['Homework'];
export type HomeworkTick = components['schemas']['HomeworkTick'];
export type HomeworkState = 'open' | 'done' | 'overdue' | 'ended';
type Dated = Pick<Homework, 'starts_on' | 'due_on' | 'per_week' | 'ticks'>;

const DAY_MS = 86_400_000;
const at = (day: string) => Date.parse(`${day}T00:00:00Z`);
export const addDays = (day: string, n: number): string => new Date(at(day) + n * DAY_MS).toISOString().slice(0, 10);

export function stateOf(h: Dated, today: string): HomeworkState {
  if (h.per_week) return h.due_on && h.due_on < today ? 'ended' : 'open';
  if (h.ticks.length > 0) return 'done';
  return h.due_on && h.due_on < today ? 'overdue' : 'open';
}

export type Week = { from: string; to: string; target: number; done: number };

/** The weeks of repeating homework, counted from the day it was given. A short last week asks for at most as many ticks as it has days. */
export function weeksOf(h: Dated): Week[] {
  const weeks: Week[] = [];
  if (!h.per_week || !h.due_on) return weeks;
  for (let from = h.starts_on; from <= h.due_on; from = addDays(from, 7)) {
    const end = addDays(from, 6);
    const to = end < h.due_on ? end : h.due_on;
    const days = (at(to) - at(from)) / DAY_MS + 1;
    weeks.push({ from, to, target: Math.min(h.per_week, days), done: h.ticks.filter((t) => t.day >= from && t.day <= to).length });
  }
  return weeks;
}

/** The week `today` is in; null before the first, after the last, and for homework to do once. */
export const weekAt = (h: Dated, today: string): Week | null => weeksOf(h).find((w) => w.from <= today && today <= w.to) ?? null;

const isReached = (w: Week) => w.done >= w.target;
export function weeksReached(h: Dated): { reached: number; total: number } {
  const weeks = weeksOf(h);
  return { reached: weeks.filter(isReached).length, total: weeks.length };
}

export const isTicked = (h: Dated, day: string) => h.ticks.some((t) => t.day === day);

/** Nothing left to do now: done, or this week's ticks are there (after the end: those of every week). What a coach counts. */
export function isUpToDate(h: Dated, today: string): boolean {
  if (!h.per_week) return h.ticks.length > 0;
  const week = weekAt(h, today);
  if (week) return isReached(week);
  const { reached, total } = weeksReached(h);
  return reached === total;
}

/** The last day, or for repeating homework the end of this week; without one it comes last. */
const deadline = (h: Dated, today: string) => weekAt(h, today)?.to ?? h.due_on ?? '9999';

/**
 * What an archer can do today, soonest first. Homework ticked today stays (at the end) until tomorrow, so a tick by mistake can
 * be taken back where it was made.
 */
export function forToday<T extends Dated>(rows: readonly T[], today: string): T[] {
  const ticked = (h: T) => isTicked(h, today);
  return rows
    .filter((h) => h.starts_on <= today && stateOf(h, today) !== 'ended' && (ticked(h) || !isUpToDate(h, today)))
    .sort((a, b) => Number(ticked(a)) - Number(ticked(b)) || deadline(a, today).localeCompare(deadline(b, today)));
}

/** Homework given together, newest first (the rows come in that order). */
export function byGroup<T extends Pick<Homework, 'group'>>(rows: readonly T[]): T[][] {
  const groups = new Map<string, T[]>();
  for (const h of rows) groups.set(h.group, [...(groups.get(h.group) ?? []), h]);
  return [...groups.values()];
}

/** A link as typed, with https:// in front when it has none; null when it cannot be one. */
export function cleanLink(text: string): string | null {
  const link = text.trim();
  if (!link) return '';
  const url = /^[a-z][a-z0-9+.-]*:/i.test(link) ? link : `https://${link}`;
  try {
    const { protocol, hostname } = new URL(url);
    return protocol === 'https:' && hostname.includes('.') ? url : null;
  } catch {
    return null;
  }
}
