# Team statistics in the browser (#206)

Design: [web-coach-tools.md](../design/web-coach-tools.md#team-statistics-206-decided-2026-12-01). Date: 2026-12-01.

## Server

- [x] `server/training/team_stats.py`: `compute_team_stats(members, last, shots, volume, now, tz, weeks, face, distance, averages)`, pure, plain rows like `compute_ranking`. Weeks via `stats.week_start`; arrows = shots + volume entries; averages per week only over scored arrows on the chosen face and distance (a miss counts 0); default face and distance = most arrows of the team in the period; `choices` lists every face and distance shot with its arrows.
- [x] `TeamStatsView` at `/api/teams/<id>/stats/`: member and coach of the team (404 / 403 as the overview), `weeks` 1 to 52 (default 12), `tz`, `face` and `distance_m` together; sessions `visible_to(request.user)`; last session per archer as in the overview; averages and choices only when `team.show_ranking`.
- [x] Serializer, OpenAPI schema, `test_visibility` route classified.
- [x] Tests: pure function (weeks in a time zone, volume counts for arrows not for averages, miss is 0, default face, empty weeks), view (archer 403, other team 404, ranking off leaves averages out, a private session of an archer is counted as in the app, bad parameters 400).

## Browser

- [x] `npm run types:api`.
- [x] `ScoreChart` and `GroupTrend`: unit system as a prop; `StatsView` passes `useUnits`. No change on the phone screen.
- [x] Sidebar entry "Statistics"; routes `teams/:team/stats` and `teams/:team/stats/archers/:archer`.
- [x] `TeamStatsPage`: period chips, the table (sticky names and head, week cells tinted by arrows, empty weeks visible), with the switch the face and distance choice, the averages table and `TeamTrendChart` (inline SVG, one line per archer, hover shows name and value).
- [x] `ArcherStatsPage`: `VolumeChart`, per face and distance `ScoreChart` and `GroupTrend`, from `/api/stats/?owner=&weeks=&tz=`.
- [x] Texts en/de.
- [x] Logic that is not drawing (tints, the lines' points, the week columns) in `src/lib`, with Vitest.

## Finish

- [x] pytest, Vitest, type-check, `build-web`.
- [x] Dev stack on :8080: a team with and without the switch, CSP console clean, light and dark.
- [x] Phone: the statistics screen unchanged after the units prop (distance and centimetres as before, dark theme).
- [x] Docs (status line, CHANGELOG).
- [x] PR.
