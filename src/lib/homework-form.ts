// The fields of a homework form as they go to the server, or the message key of what is wrong with them.
import { addDays, cleanLink } from './homework.ts';
import type { HomeworkText } from './homework-store.ts';

export type HomeworkDraft = { title: string; description: string; link: string; due_on: string };

/** What repeating homework starts with: the last day of the fourth week. */
export const usualLastDay = (startsOn: string) => addDays(startsOn, 27);

export function homeworkText(draft: HomeworkDraft, startsOn: string, repeating: boolean): { body: HomeworkText; problem: '' } | { body: null; problem: string } {
  const wrong = (key: string) => ({ body: null, problem: `homework.${key}` });
  const title = draft.title.trim();
  const link = cleanLink(draft.link);
  if (!title) return wrong('needTitle');
  if (link === null) return wrong('badLink');
  if (repeating && !draft.due_on) return wrong('needDue');
  if (draft.due_on && draft.due_on < startsOn) return wrong('dueBefore');
  return { body: { title, description: draft.description.trim(), link, due_on: draft.due_on || null }, problem: '' };
}
