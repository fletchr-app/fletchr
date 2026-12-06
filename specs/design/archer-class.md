# Archer class

Status: implemented
Issue: #230. Plan: [2026-12-06-archer-class.md](../plans/2026-12-06-archer-class.md). Uses the details of #228 (affiliations, bow types, gender, date of birth). Classes per tournament: #173, [competitions.md](competitions.md).

## What it is

The archer's class (Jugend, Herren, U18, ...) for the current season, calculated by the server from the date of birth, the gender, the bow types and the association. Nothing is stored for it, so a new season needs no job. A coach may set another class for one season.

## Tables

`shared/archer-classes.json` holds one table per association, maintained in the repository; a release brings updates.

- **DSB** (Sportordnung part 6, table for the sport years 2026-2028, as of 04.11.2025): Schüler B 11-12 (22/23), Schüler A 13-14 (20/21), Jugend 15-17 (30/31), Junioren 18-20 (40/41), Herren/Damen 21-49 (10/11), Master 50-65 (12/13), Senioren 66 and older (14/15). The numbers are for recurve (male/female); compound adds 100, barebow 200 (from the NSSV discipline plan). Longbow and traditional get the class without a number.
- **World Archery** (Book 2, 4.2, version 2026-01-27): U15, U18, U21, Open, 50+. No numbers. Open is open to everybody; it is suggested from 21 to 49 only, so each age has one class (the youngest that fits).
- Each table has its season start and the seasons it is valid for. The DSB table runs out with the sport year 2028; a test fails half a year before, as a reminder to add the next one.

State rules (NSSV Schüler C, merges like "b 13"), the class per discipline, distances and target faces are out of scope; the coach's class covers single cases.

## Rules

- **Which table:** an archer with a DSB association (also a state association, umbrella `dsb`) gets the DSB class only. Everybody else gets the WA class, also without any association.
- **Season:** DSB from October 1 (the sport year 2027 starts on 01.10.2026), WA from January 1. The age is the season's year minus the birth year.
- **No class** without a date of birth, and none under 11 for the DSB (no Schüler C). Without a gender the age class is shown with its name for both ("Herren/Damen", "U18") and without numbers.
- **One class per archer and season**, combined with each bow type the archer competes with: "Jugend w · 31 / 231" for recurve and barebow.

## The coach's class

- Only the coaches of a team the archer is in set it, also for an archer with an account: the DSB declaration to compete in a higher class goes through the club and binds for the whole sport year (Sportordnung 0.7.1.1). Not one of the archer's details (#228 keeps those with the archer), but the club's declaration.
- It holds for the current season of the archer's table and ends with it. One per archer, table and season; with several teams the last one wins and shows who set it. "Back to the suggestion" removes it.
- `ClassOverride(user, table, season, class_key, set_by, set_at)`. Moved by `transfer_account` (the source's wins), taken over on claim where the account has none for that table and season, in the data export (without the coach's name), deleted with the account; the coach's account going sets `set_by` to null.

## Who sees it

The class is part of the details (`details_of`): the archer and the coaches of their teams, nobody else. Coaches see an age range through it ("Jugend" is 15 to 17); they see the age on the archer screen anyway.

## API and screens

- `archer_class` in `details` (member list, `/api/archers/<id>/`) and on the own profile (`/api/me/`): `{table, season, key, name, bows: [{bow_type, number}], suggested_key, overridden, set_by, set_at}` or null.
- `GET`/`PUT`/`DELETE /api/teams/<id>/members/<user_id>/class/`: the class with the classes of the table to choose from; set (`class_key`) or remove the coach's class for the current season. Coaches of the team only.
- App: a line in "For competitions" on the profile ("Klasse (Sportjahr 2027): Jugend m · 30 / 230", who set it). Coaches get "Change": a dialog with the table's classes, the calculated one marked. `CompetitionSummary.vue`, formatting in `src/lib/archer-class.ts`.
- Browser members table: the class in the competitions cell, a star for a coach's class, season and coach in the tooltip. Changed in the app only.
