# Thumbs up and comments

Date: 2026-11-28
Status: implemented, checked on the phone with a second account on the dev server
Design: [thumbs-comments.md](../design/thumbs-comments.md)

Thumbs up and comments on sessions, on the feed cards and the session pages, with two new push types. Online only.

Markers: **[fact]** checked in the code, **[check]** verify before relying on it, **(decided)** confirmed by Tim, **(proposed)** not yet confirmed.

## Facts

- Readers of a session: `TrainingSession.objects.visible_to` (owner, coaches) and `shared_with` (teammates, level `team`) in `server/training/models.py` **[fact]**.
- Coaches and admins: `COACH_ROLES = (Role.COACH, Role.ADMIN)`, `archers_visible_to(coach)` in `core/access.py` **[fact]**.
- Push: `notify(user_id, kind, **data)`, `SWITCH` and `CHANNEL` per type, generic texts, after commit, in `server/push/notify.py` **[fact]**. Channels are created in `src/composables/usePush.ts` **[fact]**.
- Push routing in the app: `src/lib/push-target.ts`, with `hasLocalSession` for own vs. someone else's session **[fact]**.
- Coach notes keep their text when the author deletes the account (`author` SET_NULL) **[fact]** `server/notes/models.py:26`.

## Server

- [x] Models in `training` (proposed, next to the sessions): `Thumb(session, user, created_at)`, unique (session, user); `Comment(id uuid, session, author, text ≤ 1000, created_at)`. Both CASCADE on the session; CASCADE on the user too, so they go with the account (decided). Migration.
- [x] `readable_sessions(viewer)` = `visible_to` ∪ `shared_with`, one helper, used by every route below. Tests: owner, coach, teammate on `team`, teammate on `coaches` (404), stranger (404), visibility taken back.
- [x] `PUT` / `DELETE /api/sessions/<id>/thumb/`: idempotent, answer `{thumbs, mine}`. `GET /api/sessions/<id>/thumbs/`: count, `mine`, names (by `sees_person`, else "Team member").
- [x] `GET` / `POST /api/sessions/<id>/comments/`: oldest first, each with `author_name`, `author_avatar_url`, `can_delete`. `DELETE /api/comments/<id>/`: author, owner, coach or admin of a team of the owner; others 403/404. Throttle on POST (proposed 30 per hour), text trimmed, empty refused.
- [x] `social` on `FeedSessionSerializer` (annotated counts, `mine`, latest comment) without one query per row. `GET /api/me/social/`: own sessions with at least one thumb or comment, the same object.
- [x] Push: types `thumb` and `comment`, `Profile.push_thumbs` and `push_comments` (default on, migration in `core`), texts in `gettext`, tag per session, not for one's own action, only on creation. Tests with the fake FCM as for notes.
- [x] Moderation tests: a coach of another team cannot delete; an admin of the owner's team can; the owner can delete a teammate's comment.
- [x] Export: comments written, thumbs given, comments and thumbs on own sessions. Test in `privacy/tests` that deleting an account removes its comments and thumbs under other people's sessions.
- [x] `npm run types:api`. Server texts in `server/locale/`.

## App

- [x] `src/lib/social.ts` (no Vue): the `social` type, merging `/api/me/social/` into own rows, toggling a thumb in a row (optimistic count), the one-line latest comment. Tests.
- [x] `SessionRow.social`; `SessionCard` shows the thumb button with count, the comment count and the latest comment line when `social` is there. The button toggles online, disabled offline. A tap on the comment line opens the session page at the comments.
- [x] `FeedView`: loads `/api/me/social/` with the feed and on refresh; thumb toggles call the server and roll back on an error.
- [x] `SessionComments.vue`: thumbs (names), comments, field, delete with a confirmation. On `TrainingSessionView` (own) and `SessionDetailView` (others). Online only, with a line when offline.
- [x] Settings: two switches for the new pushes; channels `thumbs` and `comments` in `usePush.ts`; `push-target.ts` for `thumb` and `comment` (tests).
- [x] i18n en/de: "Daumen hoch" / "Thumbs up", never "Kudos" (decided).
- [x] CHANGELOG.md entry; privacy policy line in `site/datenschutz/` and `site/en/privacy/`.

## Not in this plan

- Telling commenters about later comments (following a thread).
- Other reactions than the thumb, editing comments, mentions, pictures in comments.
- Thumbs and comments on clips or on trainings (events).
- Reporting a comment to someone other than the team's coaches.

## Done when

- [x] `npm run type-check`, `npm test`, `cd server && uv run pytest` pass.
- [x] On the dev server with drawtest and feedmate: a thumb and a comment on each other's `team` session show on the card and the page, the owner gets the push, the author and the owner can delete, switching the session to `me` hides them from the teammate.
- [x] Checked on the phone (Dev app): card, thumb on the card, comment line to the page, writing a comment, teammate's page without delete. Not checked on the phone: the push itself and its tap (covered by tests), the offline state.
