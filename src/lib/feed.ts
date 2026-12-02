// The feed: the archer's own sessions (from the device) and those teammates shared with the team (from the server), as one list
// of rows for `SessionCard`. No Vue.
import type { components } from './api-types.ts';
import { endTotal } from './log-model.ts';
import { cardFace, fallbackTitle, maxScore } from './session-card.ts';
import type { SessionRow } from './session-rows.ts';
import { isFinished } from './session-time.ts';
import { endFromServer } from './session-view.ts';

export type FeedSession = components['schemas']['FeedSession'];

/** A teammate's session as a row: it opens the shared page (`/sessions/:id`), and carries its owner's name and picture. */
export function feedRow(s: FeedSession): SessionRow {
  const ends = s.ends.map(endFromServer);
  const scored = ends.reduce((n, e) => n + e.shots.length, 0);
  return {
    id: s.id,
    to: `/sessions/${s.id}`,
    started_at: s.started_at,
    type: s.type ?? '',
    location: s.location ?? '',
    finished: isFinished(s),
    ends: ends.length,
    arrows: scored + s.volume_arrows,
    points: ends.reduce((sum, e) => sum + endTotal(e), 0),
    title: s.title ?? '',
    description: s.description ?? '',
    fallback: fallbackTitle({ type: s.type ?? '', event: s.event_info ?? null }),
    maxPoints: maxScore(ends),
    face: cardFace({ ends }),
    person: { name: s.owner_name, avatarUrl: s.owner_avatar_url, id: s.owner },
    social: s.social,
    achievements: s.achievements,
  };
}

/**
 * Own rows and teammates' rows in one list, newest first (ties by id, as the server pages them). A row that is in both is
 * shown once, the own one: it can be edited.
 */
export function mergeFeed(own: SessionRow[], others: SessionRow[]): SessionRow[] {
  const ownIds = new Set(own.map((r) => r.id));
  const rows = [...own, ...others.filter((r) => !ownIds.has(r.id))];
  return rows.sort((a, b) => b.started_at.localeCompare(a.started_at) || b.id.localeCompare(a.id));
}

/** The cursor of the next page from the server's `next` link; null at the end. */
export function nextCursor(next: string | null | undefined): string | null {
  if (!next) return null;
  try {
    return new URL(next).searchParams.get('cursor');
  } catch {
    return null;
  }
}
