# Removing friends and blocking

Status: implemented
Issue: #181 (follow-up to [friends.md](friends.md), [one-profile.md](one-profile.md))

## Decisions (2026-11-29)

- **Remove**: either side ends a friendship. Sessions at level `friends` stop reaching the other at once. Nobody is told.
- **Block** works in both directions and only outside shared teams: two people who share a team (any role) see each other as the team rules say, block or not. Whoever does not want that leaves the team or talks to the coach.
- Outside a shared team, a block hides everything: the profile (404, as for an unknown person), the search, requests, sessions at every level including `everyone`, equipment, and their thumbs and comments under other people's sessions. Nobody is told.
- Blocking ends a friendship or an open request between the two.
- Blocks are private. Coaches neither see nor lift them, also not between minors of their team (inside the team a block does nothing anyway, and coaches can delete comments).
- Strangers keep only reading sessions at level `everyone` ([person-profile.md](person-profile.md)): blocking does not open thumbs and comments to them.
- In the app: removing and blocking on the person's profile page, a list of the people you blocked in Settings to lift a block.

## Server

- `Block(blocker, blocked, created_at)`, one row per direction, unique per pair and direction, never oneself.
- `access.shut_out(viewer)`: users blocked by or blocking `viewer`, without those who share a team with them. Applied in:
  - `openable_person` (404), `equipment_owners_for` (the `everyone` part);
  - `TrainingSession.objects.readable_by` (the public part; the friends part is gone with the friendship, the team part stays);
  - `shared_media` (public part);
  - thumbs and comments lists and `social_for` (counts and latest comment leave out their authors).
- `friends.findable_by` leaves out everyone blocked by or blocking the viewer, teammates included: a block inside a team still stops requests.
- Routes:
  - `DELETE /api/friends/requests/<id>/` also ends an accepted friendship (either side).
  - `PUT` / `DELETE /api/people/<id>/block/`: block or lift. Only for someone you may open now or blocked already, never yourself or a profile without an account. 204, repeatable.
  - `GET /api/blocks/`: the people you blocked (id, name), newest first.
  - `GET /api/people/<id>/` gains `blocked` (you blocked them; seen only inside a shared team, since outside the page is gone) and `can_block`.
- Data export lists the blocks you made. Account deletion removes both directions (cascade). Account transfer moves the source's blocks to the target, without duplicates or a block between the two.

## App

- Profile page, beside the friend buttons: "Freund entfernen" for a friend, "Blockieren" for anyone else but yourself; both with a confirmation. After a block outside a shared team the page goes back (the person is gone). Inside a team it stays and shows "Blockiert" with "Blockade aufheben".
- Settings: "Blockierte Personen" opens a list with "Aufheben" per person.
- The cached person answer for coaches (store `people`) keeps working: a coach shares a team, so a block does not hide the person.

## Not in this step

Blocking from a comment or a thumbs list (open the profile instead). Reports to coaches or the server operator.
