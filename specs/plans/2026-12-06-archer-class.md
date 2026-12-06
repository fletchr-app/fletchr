# Archer class

Status: implemented 2026-12-06, tried on an Android phone
Date: 2026-12-06

Issue [#230](https://github.com/fletchr-app/fletchr/issues/230). Uses the details of [2026-12-02-archer-details.md](2026-12-02-archer-details.md) (#228): affiliations, bow types, gender, date of birth. Tournaments with their own class lists stay with #173.

## Decisions (2026-12-06, with Tim)

- The class is calculated from date of birth, gender, bow types and association, not stored. A new season needs no job.
- Two tables, kept in the repository: DSB and World Archery. State rules (NSSV Schüler C, merges like "b.13"), distances and target faces are out of scope.
- An archer with a DSB association (umbrella `dsb`) sees the DSB class only. Everybody else sees the WA class, also without any association.
- Season start: DSB October 1 (sport year 2027 runs from 01.10.2026), WA January 1. The age that counts is the season's year minus the birth year.
- The archer sees their own class. The coaches of their teams see it too (needed for the override).
- A coach can set another class for one season. It ends with that season (DSB 0.7.1.1: the declaration binds for the whole sport year).

Proposed by Claude, taken over by Tim:

- The class goes into `details` (`details_of`, `core/serializers.py`), so it follows the rule of #228: the archer and the coaches of their teams, nobody else. Coaches do not see the date of birth of an archer with an account today; the class shows them an age range ("Jugend" is 15 to 17). Accepted as the price of the override.
- No class without a date of birth, and none below the youngest class (DSB: under 11). The coach's override still works there. Built differently: without a gender the age class is shown with its name for both ("Herren/Damen", "U18") and without numbers, since the age class does not depend on the gender; confirmed by Tim 2026-12-06.
- One age class per archer and season, combined with each bow type in `bow_types`: "Jugend m, 30 / 230" for recurve and barebow. Longbow and traditional get the age class without a number (the DSB table of part 6 has no numbers for them; *to check* in the table PDF).
- The class is computed on the server only: coaches do not get the date of birth, so the app cannot compute it for them, and one place keeps the rules.
- Class names stay as the association writes them (German for DSB, English for WA), in both app languages.

- The override is set by the coaches of the archer's teams only, also for an archer with an account, since the DSB declaration goes through the club; the archer sees it. An exception to #228 (coaches do not edit the details of an archer with an account): the override is not one of the archer's details but the club's declaration.
- One override per archer and season; with several teams the last one wins, shown with who set it.
- WA: the youngest class that fits is suggested (U18, not Open).

## Stage A: server

- [x] `shared/archer-classes.json` (version, a comment with the sources): per table `key` (`dsb`, `wa`), `season_start` (month, day), `seasons` (first and last year it is valid for), `bow_offsets` (DSB: recurve 0, compound 100, barebow 200; WA none) and `classes` (key, name, number for male and female, min and max age, either open). DSB from part 6, table for 2026-2028 (as of 04.11.2025); WA from Book 2, 4.2 (version 2026-01-27).
- [x] `core/archer_class.py`: `table_for(affiliations)`, `season_of(table, day)`, `suggest(profile, affiliations, day)` returning the season, the table, the age class and per bow type the number. A season outside the table's `seasons` gives no class (the table needs an update, logged once).
- [x] `ClassOverride(user, table, season, class_key, set_by, set_at)`, unique per user, table and season. Migration. Moved by `transfer_account`, in the export, deleted with the account; on claim taken over where the account has none for that season.
- [x] `details_of` adds `archer_class`: `{table, season, key, name, bows: [{bow_type, number}], suggested_key, overridden, set_by, set_at}` or null. The own profile (`/api/me/`) has it too.
- [x] `PUT /api/teams/<id>/members/<user_id>/class/` and `DELETE` for the current season, coaches of the team only; `GET` gives the class and the classes of the table to choose from. No throttle (the other member edits have none).
- [x] Tests: each DSB class at its limits, the season change on October 1 (DSB) and January 1 (WA), DSB over WA, no class without date of birth or gender, under 11, bow offsets, longbow without number, override for the season only and gone the next season, override by a non-coach refused, who sees `archer_class`.
- [x] OpenAPI and `npm run types:api`.

## Stage B: app and browser

- [x] `src/lib/archer-class.ts`: formatting only ("Jugend m, 30 / 230"), with Vitest.
- [x] Own profile: the class under the details, read only, with the season ("Sportjahr 2027" / "Season 2027") and a hint when a coach set it. Built differently: in `CompetitionSummary.vue`, which the own profile and the coach's view share (`ArcherDetailsView.vue` is the coach's form for a profile without an account).
- [x] Coach's view of an archer: the class and "Change" (a dialog with the table's classes, the calculated one marked, "Back to the suggestion" while a coach's class is set).
- [x] Members table in the browser (`MembersPage.vue`): the class in the competitions cell, a star when a coach set it, season and coach in the tooltip. Changed in the app only.
- [x] i18n (en, de) for the labels; class names come from the table.
- [x] `npm run type-check`, `npm test`.

## Stage C: docs and test

- [x] `specs/design/archer-class.md` (and the index): tables, season start, who sees it, override.
- [x] Privacy pages (`site/datenschutz`, `site/en/privacy`): the class is derived from the date of birth and seen by the coaches.
- [x] What's new entry (0.39.0).
- [x] Phone test (Dev app, dev server, 2026-12-06): own class without gender ("Master", no number), coach's view "Jugend m · 30 / 230", set Junioren and back to the suggestion. The season change depends on the server date, so it is tested in pytest only. Not tried: the browser table, the coach's view of an archer with an account.

## Risks

- The DSB table is valid for 2026-2028. Without an update by October 1, 2028 (start of sport year 2029) nobody gets a DSB class. A test that fails a few months before the end of `seasons` would remind us.
- That the DSB sport year starts on October 1 everywhere comes from Tim and the NSSV plan; state associations may differ. The override covers single cases.
- Showing an age range to coaches is new for archers with an account (see Decisions).
