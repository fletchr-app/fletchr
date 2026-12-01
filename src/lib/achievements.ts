// Achievements Fletchr awards on its own (specs/design/achievements.md, #213): the catalogue, how a mark looks, the list on the
// profile, and which ones are new. The server decides who has which; nothing here works the rules out. No Vue.
import catalogue from '../../shared/achievements.json';
import type { components } from './api-types.ts';

export type Achievement = components['schemas']['Achievement'];
export type Progress = components['schemas']['Progress'];
export type Shape = 'shield' | 'hex' | 'star' | 'cup' | 'flame';
type Group = { key: string; shape: Shape; steps: (number | string)[] };

export const GROUPS = catalogue.groups as Group[];
export const STREAK_GAP_HOURS = catalogue.streak_gap_hours;

/** What a mark draws: the group's shape, the colour of the step (0 bronze ... 4 ruby) and the short label in the middle. */
export type Mark = { key: string; group: string; shape: Shape; tier: number; step: number | string; label: string };

/** Short enough for the middle of a mark: 1000 → 1k, 25000 → 25k. */
export function shortNumber(n: number): string {
  return n >= 1000 && n % 1000 === 0 ? `${n / 1000}k` : String(n);
}

const FIRST_LABELS: Record<string, string> = { gold: '9', ten: '10', x: 'X' };

export function markOf(key: string): Mark | null {
  for (const g of GROUPS) {
    const tier = g.steps.findIndex((s) => `${g.key}_${s}` === key);
    if (tier < 0) continue;
    const step = g.steps[tier]!;
    const label = typeof step === 'number' ? shortNumber(step) : (FIRST_LABELS[step] ?? step);
    return { key, group: g.key, shape: g.shape, tier, step, label };
  }
  return null;
}

/** The message key and parameters of an achievement's name. */
export function nameOf(key: string): { key: string; n?: number } {
  const mark = markOf(key);
  if (!mark) return { key: 'achievements.unknown' };
  if (mark.group === 'first') return { key: `achievements.first.${mark.step}` };
  const n = mark.step as number;
  return { key: `achievements.${mark.group}${n === 1 ? 'One' : ''}`, n };
}

/** Keys the app does not know (a newer server) are left out, in the order of the catalogue. */
export function known(keys: readonly string[]): string[] {
  const order = GROUPS.flatMap((g) => g.steps.map((s) => `${g.key}_${s}`));
  return order.filter((k) => keys.includes(k));
}

export type ListItem = { mark: Mark; reached: Achievement | null; current?: number; target?: number };
export type ListGroup = { key: string; items: ListItem[] };

/**
 * The profile's list. With `progress` (your own profile) every achievement, those not reached with how far you are; without
 * (someone else's) only the reached ones. Groups without anything to show are left out.
 */
export function profileList(reached: readonly Achievement[], progress: Progress | null): ListGroup[] {
  const byKey = new Map(reached.map((a) => [a.key, a]));
  const current: Record<string, number | undefined> = progress
    ? { sessions: progress.sessions, arrows: progress.arrows, tournaments: progress.tournaments, streak: progress.streak_days }
    : {};
  return GROUPS.map((g) => ({
    key: g.key,
    items: g.steps
      .map((s): ListItem => {
        const key = `${g.key}_${s}`;
        const item: ListItem = { mark: markOf(key)!, reached: byKey.get(key) ?? null };
        if (!item.reached && typeof s === 'number' && current[g.key] !== undefined) Object.assign(item, { current: Math.min(current[g.key]!, s), target: s });
        return item;
      })
      .filter((i) => i.reached || progress),
  })).filter((g) => g.items.length);
}

/** {session id: [key, ...]} of your own list, for the cards of your sessions. */
export function bySession(list: readonly Achievement[]): Record<string, string[]> {
  const out: Record<string, string[]> = {};
  for (const a of list) if (a.session) (out[a.session] ??= []).push(a.key);
  for (const id of Object.keys(out)) out[id] = known(out[id]!);
  return out;
}

/**
 * The achievements to announce: those in `list` that were not there before. `seen` null means nothing was ever read on this
 * device: the first list counts as seen, so old achievements (and those of a fresh install) come without a hint.
 */
export function fresh(list: readonly Achievement[], seen: readonly string[] | null): Achievement[] {
  if (seen === null) return [];
  const before = new Set(seen);
  return list.filter((a) => !before.has(a.key) && markOf(a.key));
}

/** When the next session has to start to keep the running streak; null without one. */
export function streakDue(progress: Progress | null): Date | null {
  if (!progress?.streak_last || !progress.streak_days) return null;
  return new Date(new Date(progress.streak_last).getTime() + STREAK_GAP_HOURS * 3600_000);
}

/** The name of an achievement in the app's words (`t`), with its number as the locale writes it ("1.000 Pfeile"). */
export function achievementName(t: (key: string, named: Record<string, unknown>) => string, key: string, locale?: string): string {
  const name = nameOf(key);
  return t(name.key, { n: name.n === undefined ? '' : name.n.toLocaleString(locale) });
}

/** "Streak for 47 days, next session by Mon, 8 Mar" in the app's words (`t`); empty without a running streak. */
export function streakLine(t: (key: string, named: Record<string, unknown>, plural: number) => string, progress: Progress | null, locale?: string): string {
  const due = streakDue(progress);
  if (!due || !progress) return '';
  const date = due.toLocaleDateString(locale, { weekday: 'short', day: 'numeric', month: 'short' });
  return t('achievements.streakRunning', { n: progress.streak_days, date }, progress.streak_days);
}
