// What a session's card shows beyond the row: the face with the most arrows, the best possible score, the title. No Vue.
import { getFace } from './faces.ts';
import type { LogEnd, LogSession, LogShot } from './log-model.ts';
import { blocksOf } from './session-view.ts';
import { eventTitle, type EventLink } from './schedule.ts';

export type CardFace = { face: string; distance_m: string; shots: (LogShot & { x: number; y: number })[] };

/**
 * The distance and face with the most arrows (plotted and typed), with its plotted arrows; on a tie the one shot first.
 * Null when no arrow of it has a position, or when the session has no ends.
 */
export function cardFace(session: Pick<LogSession, 'ends'>): CardFace | null {
  let best: ReturnType<typeof blocksOf>[number] | undefined;
  for (const block of blocksOf(session)) {
    // blocksOf keeps the order in which the blocks first appear, so a later block only wins with strictly more arrows.
    if (!best || block.plotted.length + block.typed > best.plotted.length + best.typed) best = block;
  }
  if (!best || best.plotted.length === 0) return null;
  return { face: best.face, distance_m: best.distance_m, shots: best.plotted };
}

/** The best value one arrow can score on a face; 0 for a face that does not score. */
function bestValue(slug: string): number {
  const rings = getFace(slug)?.rings ?? [];
  return rings.reduce((max, ring) => Math.max(max, ring.value), 0);
}

/**
 * The score if every arrow shot had hit the centre. Counts the arrows shot, not `arrows_per_end`, so an end that is not
 * full yet does not lower the ratio. Null when no end is on a face that scores.
 */
export function maxScore(ends: Pick<LogEnd, 'face' | 'shots'>[]): number | null {
  let max = 0;
  let scoring = false;
  for (const end of ends) {
    const best = bestValue(end.face);
    if (best > 0) scoring = true;
    max += best * end.shots.length;
  }
  return scoring ? max : null;
}

/**
 * The title shown when the archer gave none: the training's name, else the session type. `key` is an i18n key, `text`
 * a name written by someone.
 */
export function fallbackTitle(session: { type: string; event?: { name?: string; kind?: string | null } | null }): { key: string } | { text: string } {
  if (session.event) {
    const title = eventTitle({ name: session.event.name ?? '', kind: (session.event.kind ?? undefined) as EventLink['kind'] });
    return session.event.name ? { text: title } : { key: title };
  }
  return { key: `sessionType.${session.type || 'unset'}` };
}
