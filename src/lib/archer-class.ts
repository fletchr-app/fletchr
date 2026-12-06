// The archer's class for the current season (#230) as the server calculates it (server/core/archer_class.py), and how it is
// written in a line: "Jugend w · 31 / 231". The class names come from the association's table, so they are not translated.
export type ClassBow = { bow_type: string; number: number | null };
export type ArcherClass = {
  table: 'dsb' | 'wa';
  season: number;
  key: string;
  name: string;
  bows: ClassBow[];
  suggested_key: string | null;
  overridden: boolean;
  set_by: string | null;
  set_at: string | null;
};

/** The class numbers of the bow types that have one (DSB, with a gender), in the order of the bow types. */
export function classNumbers(c: ArcherClass): string {
  return c.bows
    .map((b) => b.number)
    .filter((n): n is number => n !== null)
    .join(' / ');
}

/** Name and numbers in one line. */
export function classLine(c: ArcherClass): string {
  const numbers = classNumbers(c);
  return numbers ? `${c.name} · ${numbers}` : c.name;
}

/** The message key of the season's word: the DSB counts sport years (from October 1), WA calendar years. */
export const seasonKey = (c: Pick<ArcherClass, 'table'>): string => (c.table === 'dsb' ? 'archerClass.sportYear' : 'archerClass.season');
