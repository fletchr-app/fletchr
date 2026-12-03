# Homework

Status: implemented
Issue: #177
Date: 2026-12-03
Builds on: [checklists-and-badges.md](checklists-and-badges.md), [offline-sync.md](offline-sync.md), [push-notifications.md](push-notifications.md)

A coach gives archers exercises to do until the next training or a date ("3x a week 30 arrows at 18 m, focus on the release"). The archer sees what is open, ticks it off, and the coach sees who did it. Coach notes and the goals of an evaluation are free text: nobody can tick them off or follow them up.

## Decisions (2026-12-03)

- **Separate from checklists** (decided in #178): a checklist item is "can do this" and the coach ticks it, homework is "do this by then" and the archer ticks it.
- **One row per archer.** Homework for several archers or a whole team makes a row for each, with the same `group`. The coach changes or withdraws one archer's row or all of them. Someone who joins the team later does not get it.
- **Once, or x times a week until a date.**
- **The archer ticks**, with an optional comment, also offline. Nothing is counted from sessions: an arrow count does not show whether someone worked on their release.
- **The coach ticks for archers without an account**, who cannot sign in. For everyone else only the archer ticks.
- **Only the archer and the coaches of that team see it**, with the comments.
- **A web link** can be attached, nothing else for now.
- **Push** to the archer for new homework. None to the coach when it is done: a whole team would cause too many.
- **Evaluation goals stay as they are**, free text without a date.
- **Also in the browser** for coaches (give, who has done it, change, withdraw; [web-coach-tools.md](web-coach-tools.md)). Ticking stays in the app.

## Repeating homework

- `per_week` is 1 to 7, and a last day is required. One tick per day at most, so "daily" is 7.
- **Weeks count from the day it was given**, not from Monday. Otherwise "3x a week" given on a Saturday starts with a week nobody can finish. The last week can be shorter; it asks for at most as many ticks as it has days.
- The archer sees the current week (2 of 3). After the last day it shows how many weeks were reached (3 of 4).

| | Open | Done | Overdue | Ended |
|---|---|---|---|---|
| Once | no tick yet | one tick | no tick and the date has passed | - |
| x times a week | until the last day | - | - | after the last day, with the weeks reached |

Once without a date stays open until it is ticked or withdrawn. The state is not stored: the app works it out from the ticks and the phone's date (`src/lib/homework.ts`).

## Model (server, new app `homework`)

- `Homework`: `uid` and `group` (both made by the app), team, archer (also a profile without an account), title, description, `link` (https only), `starts_on`, `due_on` (optional for once), `per_week` (empty: once), created_by, created_at, updated_at.
- `HomeworkTick`: homework, `day`, comment, ticked_by, ticked_at. One per homework and day.

`starts_on` and `day` are dates on the phone. The server refuses a day before `starts_on` or more than one day ahead of its own date (time zones).

Also to extend: `core/transfer.py` (every link to a user), the data export, `Tombstone.Kind` and `GET /api/gone/`.

## Who may do what

| | Coach of the archer in that team | The archer | Others |
|---|---|---|---|
| Give, change, withdraw | yes (any coach of the team) | no | no |
| Read, with ticks and comments | yes | yes | no |
| Tick and untick | only for an archer without an account | yes | no |

The rules are those of checklists (`readable`, `may_write` with `note_teams`): an archer who leaves the team keeps their homework, the coaches no longer see it.

## API

| Route | What |
|---|---|
| `GET /api/homework/` | what you may read, with the ticks; `archer`, `updated_after` |
| `PUT /api/homework/groups/<group>/` | give homework: the text and a list of `{uid, archer}` |
| `PATCH`, `DELETE /api/homework/groups/<group>/` | change or withdraw it for everyone in the group |
| `PATCH`, `DELETE /api/homework/<uid>/` | the same for one archer |
| `PUT`, `DELETE /api/homework/<uid>/ticks/<day>/` | tick and untick |

- Giving is safe to repeat: rows that exist stay as they are, withdrawn ones are not made again, and only new rows send a push. Archers you no longer coach are left out; when none is left the answer is 403.
- Title, description, link and date can be changed. `per_week` cannot, since the ticks so far would mean something else: withdraw it and give it again.
- Withdrawing deletes the ticks too, so the app asks first when there are any.

## Offline

As checklists do it (offline-sync.md, "Checklists on the phone"): one file per account with the homework you may read and the writes still on their way.

- **Offline:** ticking and unticking, and giving homework. Coaches give it at the end of a training, often without reception.
- **Online only:** changing and withdrawing.
- A newer write for the same homework and day replaces the waiting one. A tick for homework withdrawn meanwhile is answered with 410 and shows as failed.
- **Only recent homework is kept on the phone.** Twenty archers with one item a week make about 1000 rows a year. The list leaves out what was done or ended more than 90 days ago, and the first pull of an app run drops it from the phone. With `archer` the server returns everything, for the archer's full list.

## Screens

- **Start (feed), archer:** a card above the feed with what is left to do, soonest date first, at most three, each with a button to tick it. Repeating homework leaves it when the week is reached. Ticked today it stays until tomorrow, so a tick by mistake can be taken back. Not there when nothing is open.
- **You, archer:** a "Homework" section with what is open and a link to the full list (open, done, ended).
- **Homework page** (`/homework/:uid`): text, link, date, ticks with comments. The archer ticks here with a comment, also for an earlier day.
- **Archer page, coach:** the same section with a plus to give homework to this archer.
- **Team, coach:** "Homework" next to Checklists and Badges: what was given, newest first, with how many have done it. A tap shows the archers one by one. "New homework" picks the archers, everyone by default.
- Without an account (local mode): nothing, there is no coach.

## Push

New type `homework` to the archer, switch `push_homework` in Settings, channel `homework`. The text is generic ("New homework from your coach"), the data has the uid only. A tap opens the homework page.

Pushes are sent within the request, with up to 5 seconds per person (`BUDGET_S` in `push/notify.py`). Homework for 20 archers could take 100 seconds when Firebase is slow, so all archers of one homework share 15 seconds (`GROUP_BUDGET_S`); whoever is left after that gets no push and sees the homework in the app.

## Not now

Templates or a library of exercises, PDFs, photos or clips, linking a session, comment threads, reminders before the date, a count on the team overview, homework on a checklist item.

## Open

- Should the archer be able to hide overdue homework they will not do? Proposed no: the coach withdraws it.
