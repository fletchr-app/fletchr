# Friends

Status: implemented (#77, third step), checked on the phone (Dev app) with three accounts on the dev server
Date: 2026-11-29
Builds on: [feed.md](feed.md), [thumbs-comments.md](thumbs-comments.md), [session-visibility.md](session-visibility.md). Plan: [2026-11-29-friends.md](../plans/2026-11-29-friends.md).

Archers can find each other by name, send a friend request, and accept or decline it. A session shared with friends reaches the team and the friends, in the feed with thumbs up and comments as for teammates. Level `everyone` (Alle) is the next step, not this one (decided 2026-11-29).

Markers: **[fact]** checked in the code, **[check]** verify before relying on it, **(decided)** confirmed by Tim, **(proposed)** my suggestion, not yet confirmed.

## Decisions

- **Mutual**: a friendship needs a request and its acceptance (decided 2026-11-29). No following.
- **Level `friends`** on the one ordered scale, between `team` and `everyone`: `me` < `coaches` < `team` < `friends` < `everyone`. It means "team and friends"; friends but not the team is not possible (decided 2026-11-28, [session-visibility.md](session-visibility.md)). Replaces the name `followers` used there, since there is nobody who follows.
- **`everyone`** means every registered user of this server, not the web (decided 2026-11-29). For sessions it comes in the next step. For the profile it comes now: it is what makes someone findable.
- **Search by name** (decided 2026-11-29). Someone who hides their name is not found.
- **Minors** (under 18 by `date_of_birth`; unknown age counts as adult, as for video **[fact]** `Profile.video_allowed`): at most `team` for the profile, so never found by strangers; at most `friends` for sessions; friend requests only with people who share a team with them (decided 2026-11-29, until the legal review #63 says otherwise).
- **Not in this step**: push for requests and acceptances (#180, done in [push-notifications.md](push-notifications.md)), removing a friend and blocking (#181, done in [blocking.md](blocking.md)), level `everyone` for sessions (done in [person-profile.md](person-profile.md), on the profile page rather than a place to browse).

## Who is found

`GET /api/people/?q=` with at least 2 characters, matched against the profile name (not the email, which would let anyone probe addresses). Found are accounts (not profiles without an account, not deactivated ones), other than the viewer, who are not minors, and either:

- show their name to everyone (`Profile.visibility` = `everyone`), or
- show their name to the viewer already (a teammate whose name the roster shows, a friend).

At most 20, by name. Each result says where the viewer stands: nothing yet, friend, request sent, request received.

## Names between friends

A friend sees your name and picture, whatever your profile visibility (proposed). Reason: sending a request shows your name to the person you ask (they cannot decide otherwise), and accepting shows yours to them. Without this, someone at the default (`team`) who shares a session with friends would reach nobody, since the feed leaves out sessions whose owner's name is hidden ([feed.md](feed.md)). So the profile choices become Nur ich / Trainer / Team / Alle (findable); there is no profile level `friends`. The picture still follows the consent rule for minors **[fact]** `avatar_allowed`.

In code: `relation_to` and `relations_of` know a fourth relation, `friends`, for friends who share no team (a teammate stays `team`, a coach stays `coaches`: the closer relation wins). `sees_person` says yes for `friends`, and for someone with no relation when the profile is `everyone`.

## Requests

- `POST /api/friends/requests/ {user}`: the person must be one the search would find for the viewer; otherwise 404, the same answer as for an id that does not exist, so ids cannot be probed. A minor (either side) needs a shared team. When the other person has already asked the viewer, this accepts their request instead. Already friends or already asked: 400. Throttled (`friend_request`, 30 a day).
- `POST /api/friends/requests/<id>/accept/`: only the person asked.
- `DELETE /api/friends/requests/<id>/`: the person asked declines, or the sender takes it back. Also ends an accepted friendship, either side ([blocking.md](blocking.md)). No notification either way.
- `GET /api/friends/`: friends, requests received, requests sent, each with name and picture.
- One row per pair, whoever asked (a unique constraint on the smaller and the larger id), so crossing requests cannot make two.

## What a friend sees

The same as a teammate ([feed.md](feed.md), "What a teammate sees"): the card in the feed, the session page with results, title, description, photos and videos, but not notes, ratings, goals, weather or equipment; thumbs up and comments. In code: `TrainingSession.objects.shared_with` gets a second branch (friends, level `friends`), and everything built on it follows: the feed, the shared session page, `shared_media`, `readable_sessions` for thumbs and comments. `visible_to` (the coach read) does not change.

A comment on a friend's session by someone the viewer does not know shows as "Team member", as today (the commenter can only be the owner's coach, teammate or friend) **[check]** whether a neutral word reads better.

## App

- The visibility choice for a session and the default in Settings get **Team und Freunde** after **Mein Team** (the level includes the team, so the label says so), with a hint that friends see it in their feed with the name. On the session notes screen the choice became a select box, since four chips wrap (decided 2026-11-29). A card shared with friends shows a heart instead of the people icon.
- The profile visibility in Settings gets **Alle (in der Suche zu finden)**. A minor who picks it gets the server's refusal as the error under the choice (the app does not hide it) **[check]** whether hiding it reads better.
- A **Friends** screen (`/friends`), from the menu on Du: a search field (results as you type, from 2 characters), requests received (accept, decline), requests sent (take back), friends. Online only, like comments.
- Start shows a line "n friend requests" above the cards while there are open requests, leading to the screen. With push off this is how someone learns of a request (proposed).

## Data

- `Friendship(from_user, to_user, created_at, accepted_at)`: `accepted_at` empty while it is a request. Deleted with either account.
- Data export: friends and open requests in both directions.
- Account transfer moves friendships; a friendship between the two accounts goes, a pair both had stays once.
- The privacy policy gets a line on search and friends.
