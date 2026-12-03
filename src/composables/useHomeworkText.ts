import { useI18n } from 'vue-i18n'

import { type Homework, stateOf, weekAt, weeksReached } from '@/lib/homework'

/** The words about homework that several screens show: a day, and where it stands. */
export function useHomeworkText() {
  const { t, locale } = useI18n()
  const day = (iso: string) => new Date(`${iso.slice(0, 10)}T00:00`).toLocaleDateString(locale.value, { weekday: 'short', day: 'numeric', month: 'short' })

  /** Where it stands, without the last day; empty for homework to do once that is open. */
  function status(h: Homework, today: string): string {
    const state = stateOf(h, today)
    if (state === 'ended') return t('homework.weeks', weeksReached(h))
    if (state === 'done') return t('homework.doneOn', { date: day(h.ticks.at(-1)!.day) })
    if (state === 'overdue') return t('homework.overdue', { date: day(h.due_on!) })
    const week = weekAt(h, today)
    return week ? t('homework.week', { done: week.done, target: week.target }) : ''
  }

  const until = (h: Pick<Homework, 'due_on'>) => (h.due_on ? t('homework.until', { date: day(h.due_on) }) : t('homework.noDate'))

  /** Both in one line, for a list. */
  const line = (h: Homework, today: string) => [status(h, today), stateOf(h, today) === 'open' ? until(h) : ''].filter(Boolean).join(' · ')
  return { day, status, until, line }
}
