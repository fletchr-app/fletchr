// Wording and ordering for the team admin screens. No React, so it is tested with `npm test`.

export type TeamRole = 'archer' | 'coach' | 'admin';
export const TEAM_ROLES: TeamRole[] = ['archer', 'coach', 'admin'];

/**
 * What a role change means for who can see whose training, to show before it is confirmed: the key of the
 * text (roleChange.*), or null when nothing changes. Coaches and admins read the training of archers; a
 * coach's own training is private unless they opt in.
 */
export function roleChangeWarning(from: TeamRole, to: TeamRole): string | null {
  if (from === to) return null;
  if (to === 'archer') return 'roleChange.toArcher';
  if (from === 'archer') return to === 'admin' ? 'roleChange.archerToAdmin' : 'roleChange.archerToCoach';
  return to === 'admin' ? 'roleChange.coachToAdmin' : 'roleChange.adminToCoach';
}

const rank: Record<string, number> = { admin: 0, coach: 1, archer: 2 };

/** Admins first, then coaches, then archers, each by name. */
export function sortMembers<T extends { role: string; name: string; email: string }>(members: T[]): T[] {
  return [...members].sort(
    (a, b) =>
      (rank[a.role] ?? 3) - (rank[b.role] ?? 3) ||
      (a.name || a.email).localeCompare(b.name || b.email, undefined, { sensitivity: 'base' }),
  );
}

/** Longest name the server takes (ArcherNameSerializer). */
export const MAX_NAME_LENGTH = 150;

/** One line of a pasted name list and why it would not be added: already in the team, twice in the list, or too long. */
export type ListedName = { name: string; problem: 'inTeam' | 'twice' | 'tooLong' | null };

const sameName = (a: string, b: string) => a.localeCompare(b, undefined, { sensitivity: 'base' }) === 0;

/**
 * The names in a pasted list, one per line, as copied from a course list or a spreadsheet: empty lines skipped,
 * a leading number or bullet ("1.", "2)", "-", "•") dropped, tabs and runs of spaces made one space (first and last
 * name in two columns). A name that is in the team already, or earlier in the list, is marked, case and accents
 * ignored; so is one the server would refuse as too long.
 */
export function namesFromList(text: string, teamNames: string[]): ListedName[] {
  const seen: string[] = [];
  const names: ListedName[] = [];
  for (const line of text.split(/\r?\n/)) {
    const name = line
      .replace(/^\s*(?:\d+[.)]|[-*•–])\s+/, '')
      .replace(/\s+/g, ' ')
      .trim();
    if (!name) continue;
    let problem: ListedName['problem'] = null;
    if (name.length > MAX_NAME_LENGTH) problem = 'tooLong';
    else if (teamNames.some((n) => sameName(n, name))) problem = 'inTeam';
    else if (seen.some((n) => sameName(n, name))) problem = 'twice';
    seen.push(name);
    names.push({ name, problem });
  }
  return names;
}

/** The day a code stops working, as the reader's language writes it (for the share texts). */
export function untilDate(expiresAt: string, locale?: string): string {
  return new Date(expiresAt).toLocaleDateString(locale, { day: 'numeric', month: 'long', year: 'numeric' });
}
