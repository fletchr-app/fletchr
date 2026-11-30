// What "Read scores aloud" says (#179), as message keys with their numbers: the screen turns them into words in the app
// language and speaks them (`useSpeech`). No Vue.
import type { LogShot } from './log-model.ts';

export type Call = { key: string; params?: Record<string, number> };

/** One arrow: "X", "miss", or its value. Nothing for an arrow without a score. */
export function arrowCall(shot: LogShot): Call | null {
  if (shot.is_miss) return { key: 'speech.miss' };
  if (shot.is_x) return { key: 'speech.x' };
  return shot.value === null ? null : { key: 'speech.value', params: { n: shot.value } };
}

const score = (s: LogShot) => `${s.is_miss}/${s.is_x}/${s.value}`;

/**
 * The arrow to announce after the arrows of an end changed: a new one, or one whose score changed (moved across a line).
 * Nothing when arrows were only removed, renumbered or moved within their ring.
 */
export function changedShot(before: readonly LogShot[], after: readonly LogShot[]): LogShot | null {
  const old = new Map(before.map((s) => [s.id, score(s)]));
  return [...after].reverse().find((s) => old.get(s.id) !== score(s)) ?? null;
}

/** A confirmed end: its number (from 1), its total and the total of the session so far. */
export function endCall(number: number, total: number, sessionTotal: number): Call {
  return { key: 'speech.end', params: { n: number, total, sum: sessionTotal } };
}
