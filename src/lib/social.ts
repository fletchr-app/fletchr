// Thumbs up and comments on the cards (specs/design/thumbs-comments.md). No Vue.
import type { components } from './api-types.ts';
import type { SessionRow } from './session-rows.ts';

export type Social = components['schemas']['Social'];
export type OwnSocial = components['schemas']['OwnSocial'];

export const NO_SOCIAL: Social = { thumbs: 0, mine: false, comments: 0, latest: null };

/** `/api/me/social/` as a map by session id. */
export function socialById(rows: OwnSocial[]): Record<string, Social> {
  return Object.fromEntries(rows.map(({ session, ...social }) => [session, social]));
}

/**
 * Rows with what others did with them: a row keeps the `social` it came with (teammates' rows from the feed), own rows take
 * theirs from `own` or start empty, and `changed` (thumbs given on this screen) wins over both. A team training without a
 * session of the archer (`event`) is not a session: it gets none.
 */
export function withSocial(rows: SessionRow[], own: Record<string, Social>, changed: Record<string, Social> = {}): SessionRow[] {
  return rows.map((r) => (r.event ? r : { ...r, social: changed[r.id] ?? r.social ?? own[r.id] ?? NO_SOCIAL }));
}

/** The thumb pressed: shown at once, before the server answers. */
export function toggledThumb(social: Social): Social {
  return { ...social, mine: !social.mine, thumbs: Math.max(0, social.thumbs + (social.mine ? -1 : 1)) };
}

/** The latest comment as one line for the card: "Name: text", line breaks as spaces. */
export function latestLine(social: Social): string {
  if (!social.latest) return '';
  return `${social.latest.author_name}: ${social.latest.text.replace(/\s+/g, ' ').trim()}`;
}
