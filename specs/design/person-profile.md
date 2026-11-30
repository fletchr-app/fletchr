# Person profile and level Alle

Status: implemented; the page split (narrow `PersonView`, guard on `/archers/:id`) is replaced by [one-profile.md](one-profile.md). Level `everyone` and the stranger rules stay as described here.
Date: 2026-11-29
Builds on: [friends.md](friends.md), [feed.md](feed.md), [thumbs-comments.md](thumbs-comments.md). Issue #183, fourth step of #77. Plan: [2026-11-29-person-profile.md](../plans/2026-11-29-person-profile.md).

A tap on a person (in the Friends screen, on a feed card, on a comment, in the team roster) opens their profile: name, picture, where you stand, and the sessions they share with you. Sessions can now be shared with **Alle**: they show on the profile for everyone who can open it, never in the feed of strangers.

Markers: **[fact]** checked in the code, **[check]** verify before relying on it, **(decided)** confirmed by Tim, **(proposed)** my suggestion, not yet confirmed.

## Decisions

- **Alle is not in the feed** of people who are neither team nor friends (decided 2026-11-29). Its place is the profile. Team and friends still get such a session in the feed, since `everyone` includes them (the scale is ordered).
- **Profile page and Alle in one step** (decided 2026-11-29): without the page, Alle would do nothing.
- **Strangers only read** Alle sessions (decided 2026-11-29): the card, the session page, thumbs and comments, but they give no thumbs up and write no comments. Blocking (#181, [blocking.md](blocking.md)) did not change that (decided 2026-11-29).
- **One page** for everyone (decided 2026-11-29), its content by relation. A coach of the archer gets today's coach view unchanged; everyone else gets the narrow profile. In code: every link goes to `/archers/:id`; a route guard (`coachOrPerson`) asks the server and sends everyone without the coach view to `/people/:id` (`PersonView`) and the viewer themselves to `/you`. Ionic needs one page component per route, so the two views stay two components. Offline the guard lets the coach view open as before.
- **Entry points** (decided 2026-11-29): Friends screen (friends, requests, search results), the head of a feed card, the author of a comment, the team roster.
- **Minors** cannot share with Alle (`MINOR_MAX = "friends"`, already **[fact]** `core/audience.py`) and cannot be found by strangers (`MINOR_PROFILE_MAX = "team"`), so a stranger never sees a minor's profile.

## Who opens a profile

`GET /api/people/<id>/` answers for a person the viewer sees by name (`sees_person(relation_to(viewer, person), ...)`): the viewer themselves, their coaches and teammates as the profile visibility allows, friends always, anyone when the profile is `everyone`. Otherwise 404, the same as for an id that does not exist. Profiles without an account: only their coaches, who get the coach view.

The answer: `id`, `name`, `avatar_url`, `relation` (`me`, `coaches`, `team`, `friends` or empty), `state` and `request` as in the search (friend, request sent, received, nothing), and `coach_view` (the viewer may read this archer's training as coach, `archers_visible_to`; the page decides by this, not by `relation`, since a coach who does not shoot is `coaches` but has no training to show), and `can_ask` (a friend request is possible; false for a minor viewer and a stranger, `may_ask`). A minor with `everyone` left over from before a corrected birth date is not opened by strangers.

## Which sessions it shows

`GET /api/people/<id>/sessions/`, newest first, paged like the feed, as feed cards (`FeedSessionSerializer`): the person's sessions in `shared_with(viewer)` (team and friends, as in the feed) plus their sessions at `everyone` when the viewer may open the profile at all. In code a third read beside `visible_to` and `shared_with`: `TrainingSession.objects.public()` = visibility `everyone`, owner has an account and profile `everyone`, owner not a minor (age can change after the choice, if a coach corrects a birth date **[check]** whether that can happen).

An Alle session whose owner's profile is not `everyone` reaches only team and friends, since nobody else can open the profile. The hint under the choice says so.

The session page (`GET /api/sessions/<id>/`) gives a public session as `SharedSessionSerializer`, the same narrow read a teammate gets. Photos and videos of a public session are readable (`shared_media`), for adults only, as above. Thumbs and comments: `readable_sessions` (read) includes public sessions; giving a thumb or writing a comment needs the coach read or `shared_with` (`reactable_sessions`); otherwise 403. `GET /api/sessions/<id>/thumbs/` says `can_react`, so the session page hides the comment field and disables the thumb. Comments carry `author_id` when the name is shown, for the link.

Public photos and videos are in `GET /api/media/` only with `session`: without it the list would hold every public photo of the server.

The own profile (`relation` `me`) opens the Du tab instead.

## App

- `PersonView` (`/people/:id`): picture and name, the button for where you stand (Anfragen, Annehmen, Zurückziehen, "Befreundet", as in the Friends screen; also for a teammate, whom the search already finds **[fact]** `findable_by`), and the session cards with thumbs and comments, like the feed. On a card of a stranger the thumb button is disabled.
- The visibility choice for a session and the default in Settings get **Alle** after **Team und Freunde**, with a hint that says who opens the profile and that strangers neither see it in the feed nor react. A card at `everyone` shows a globe. For clips without a session `everyone` works like `coaches`, as `team` and `friends` do.
- Links: the Friends screen rows, the head of `SessionCard` (avatar and name, when the row has an owner id), the comment author (the server sends `author_id` when the name is shown), the roster rows.

## Data

No new tables. `ACCEPTED` gets `everyone`. The privacy policy: sessions shared with Alle can be seen by every registered user of the server who can open the profile.
