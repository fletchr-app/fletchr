# The schedule in the browser (#204)

Design: [web-coach-tools.md](../design/web-coach-tools.md#schedule-204-decided-2026-12-02). Date: 2026-12-02.

Planning a season at the desk: the weekly trainings, competitions and camps, a month at a glance, and what came of a training.

## Decisions (2026-12-02)

- Scope: weekly trainings, one-offs, the month view, the training page. Copying a season or a week pattern later.
- A layout of its own for the browser (a wide month with the trainings written in, a panel on the right); only the logic in `src/lib` (`schedule.ts`, `calendar.ts`) is shared. The app's screens are unchanged.
- The training page reads only: writing notes and putting things into a session stay in the app.
- Times in the browser's time zone, as the app shows them in the phone's.

## Server

- [x] Page policy: `img-src` and `media-src` also allow the S3 endpoint (and its subdomains) when `DJANGO_S3_BUCKET` is set; the media routes redirect there. `S3_ENDPOINT` is a setting now. pytest with and without a bucket.

## Browser

- [x] `scheduleApi` (`src/web/schedule-api.ts`): the app's writes (`putEvent`, `addEvent`, `deleteEvent`, `putSlot`, `deleteSlot`) without the phone's caches; a refusal carries the server's words.
- [x] Area "Schedule" in the sidebar, `SchedulePage` (`/web/teams/<id>/schedule?month=`): month grid from `monthGrid`, the agenda for its days, entries per day from `daysOf`/`dayPart`; a panel for one training (open, move, cancel or take back, change and delete a one-off) or a new one-off (a click on a free spot of a day, or "New event").
- [x] `SlotsPage` (`/web/teams/<id>/schedule/slots`): table, form for a new or changed slot, on 409 "Change from this day" (new slot from that day, the old one ends the day before), delete after a question.
- [x] `EventPage` (`/web/teams/<id>/schedule/events/<uuid>`): who took part, notes, photos and videos (one large over the page, Escape closes). An occurrence that is no row yet is made one before it opens.

## Checks

- [x] pytest, Vitest, type-check, `build-web`.
- [x] Dev stack (coach): a weekly training with a pause, the month with it, move one training (the panel stays on it), cancel and take back, cancel refused with notes linked (409 text in the panel), a camp over three days by a click on a day, the training page with two notes and two photos, a photo large, a slot time change refused and done "from 10 December".
- [ ] Not checked: photos from S3 in a browser (the dev stack stores locally), a video in the large view, deleting a one-off and a slot (dialog and route are the app's).
