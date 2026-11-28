# Thumbs up and comments

Status: implemented (#77, second step), checked on the phone with a second account on the dev server
Date: 2026-11-28
Builds on: [feed.md](feed.md). Plan: [2026-11-28-thumbs-comments.md](../plans/2026-11-28-thumbs-comments.md).

People can give a session a thumbs up and write comments under it. The word is "Daumen hoch" / "Thumbs up", not "Kudos" (decided). In code: `Thumb`, `Comment`.

Markers: **[fact]** checked in the code, **[check]** verify before relying on it, **(decided)** confirmed by Tim, **(proposed)** my suggestion, not yet confirmed.

## Who may do what

- **Read, thumb, comment**: everyone who can see the session: the owner, the owner's coaches (`visible_to`), teammates when it is shared with the team (`shared_with`). Own sessions too (decided). One read for this: `readable_sessions(viewer)` = `visible_to` ∪ `shared_with`.
- **Thumbs up**: one per person and session, on or off. No other reactions (decided).
- **Delete a comment**: its author, the session's owner, and the coaches and admins of the owner's teams (decided). No editing (decided).
- **Visibility taken back** (team to coaches or me): thumbs and comments stay stored, but only those who can still see the session see them (decided). They follow the session, nothing of their own.
- **Name and picture of an author**: by the existing rules (`sees_person`, `can_see_avatar`). Someone who hides their name from the team shows as "Teammitglied" / "Team member" to teammates (proposed). The owner and the coaches see the name as they do in the roster.
- Comments are plain text, at most 1000 characters (proposed), throttled per user (proposed: 30 per hour) against a stuck button or a script.

## Where it shows

- **Card** (feed and the list of own sessions under Du): a thumb button with the count, the number of comments, and the latest comment in one line (name: text, cut off) (decided). Tapping the comment line opens the session page at the comments.
- **Session page**: own (`/training/:id`, finished sessions with an account) and someone else's (`/sessions/:id`): who gave a thumbs up (names), all comments oldest first, a field to write one, a delete button where allowed. Owners and coaches of a session they see as coach get the same section.
- **Offline**: only online, like the teammates' part of the feed (decided). Without a connection the thumb button and the field are disabled and say why. No queue.

## Data for the cards

Teammates' cards come from `/api/feed/`; each item gets `social`: `{thumbs, mine, comments, latest: {author_name, text} | null}`.

Own cards come from the device, which knows nothing about other people's reactions. New `GET /api/me/social/`: the own sessions that have at least one thumb or comment, with the same `social` object. Small (most sessions have none), loaded with the feed and merged by id. The list of own sessions under Du shows them the same way (decided 2026-11-28), both through `useSessionSocial`.

## Push

- New switches `push_thumbs` and `push_comments` on `Profile`, on by default, in Settings next to the others (decided: both).
- A thumbs up tells the owner, a comment tells the owner, never for one's own action. Texts generic as for the other pushes ("Daumen hoch für deine Einheit", "Neuer Kommentar zu deiner Einheit"), the data carries the session id only **[fact]** the existing policy in `server/push/notify.py`.
- The Android tag is per session (`thumb-<session>`), so many thumbs replace one another instead of piling up. Taking a thumb back and giving it again sends again (proposed: accepted, not worth a table).
- Commenters are not told about later comments in this step (proposed). Strava does that; it needs a rule for who follows a thread.
- Tap: own session on the phone → `/training/:id?comments=1`, otherwise `/sessions/:id?comments=1` (`push-target.ts`); the page scrolls to the comments. A tap on a card's comment line does the same.
- Merging two copies of a session moves the comments to the winner; a thumb on both counts once (`merge.py`).

## Data protection

- **Export** (`privacy/export.py`): the comments one wrote (with the session's date and owner name), the thumbs one gave, the comments and thumbs on one's own sessions (proposed: they are data about one's own sessions).
- **"Delete my data"**: deletes the sessions, thumbs and comments under them go with them (cascade).
- **Deleting the account**: their comments and thumbs under other people's sessions are deleted too (CASCADE on the user), unlike coach notes, which stay as written by a former coach (decided 2026-11-28). Comments are chatter rather than records, and among minors less left behind is better.
- The privacy policy (`site/datenschutz/`, `site/en/privacy/`) has a line on who sees a session and on thumbs up and comments.
- Account transfer (`core/transfer.py`) moves comments and thumbs; a thumb both accounts gave the same session stays once.
