# One profile page

Status: implemented
Design: [one-profile.md](../design/one-profile.md)

## Server

- [x] `Profile.equipment_visibility` (default `coaches`, minors at most `friends`), migration, `ProfileSerializer`, export, transfer if needed.
- [x] Equipment read for team, friends, everyone by that level; writes unchanged.
- [x] `SharedSessionSerializer`: equipment when the level reaches the viewer.
- [x] `GET /api/people/<id>/`: `equipment` beside `coach_view`. `GET /api/people/<id>/sessions/`: coach read added for coaches.
- [x] `GET /api/media/?owner=`: public sessions of that owner.
- [x] Tests: equipment levels by relation and minors, session page equipment, sections per relation, coach cards, media by owner.

## App

- [x] `usePersonProfile(id)` replacing `useArcherProfile`; last answer kept on the device for offline.
- [x] `ArcherProfile`: relation line and friend buttons, sections left out by rights, "Trainings" as a card with thumbs and comments.
- [x] `ArcherProfileView` for everyone; `PersonView` and the guard go; the card list for others behind the arrow.
- [x] Settings: "Wer sieht meine Ausrüstung".
- [x] Du: the session card.
- [x] `npm run types:api`, locales.

## Docs

- [x] person-profile.md (superseded part), CHANGELOG, privacy policy (equipment), indexes.
- [x] pytest, Vitest, type-check, phone: Du, coach (card, sections, full session page), teammate (shared equipment, read-only list), stranger, equipment setting saved.
- [x] Coach offline on the phone (airplane mode): the cached answer gives the coach sections; back online the page reloads by itself. Offline the sections say "Noch keine Ausrüstung" / "Noch keine Trainings" instead of saying there is no connection.
