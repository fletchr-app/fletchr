import { scoreDomain } from './chart';

// The team statistics of the browser's coach tools (specs/design/web-coach-tools.md): the parts that are not drawing.

/** How strong a cell's tint is, 0 to 1: its value against the biggest (or best) one. */
export function share(value: number | null | undefined, max: number | null | undefined): number {
  if (value == null || !max || max <= 0 || value <= 0) return 0;
  return Math.min(1, value / max);
}

/** The most arrows any archer shot in one week, for the tint of the week cells. */
export function busiestWeek(rows: { weeks: number[] }[]): number {
  return Math.max(0, ...rows.flatMap((r) => r.weeks));
}

/** The visible range of the averages chart, or null when nobody has a scored week. */
export function trendDomain(rows: { averages?: (number | null)[] | null }[], best: number): { lo: number; hi: number; ticks: number[] } | null {
  const values = rows.flatMap((r) => (r.averages ?? []).filter((v): v is number => v != null));
  return values.length ? scoreDomain(values, best) : null;
}

/** An archer's weekly averages as an SVG path, broken at weeks without scored arrows. */
export function brokenLine(values: (number | null)[], x: (i: number) => number, y: (v: number) => number): string {
  let pen = 'M';
  const parts: string[] = [];
  values.forEach((v, i) => {
    if (v == null) {
      pen = 'M';
      return;
    }
    parts.push(`${pen}${x(i)},${y(v)}`);
    pen = 'L';
  });
  return parts.join(' ');
}

/** The weeks with a value, for the dots (a single week between two empty ones has no line). */
export function dots(values: (number | null)[]): { i: number; v: number }[] {
  return values.flatMap((v, i) => (v == null ? [] : [{ i, v }]));
}
