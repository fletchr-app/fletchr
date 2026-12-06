# Design docs

Living architecture/design docs, one per feature or subsystem. Kept around after landing
(`status: implemented`), not deleted.

- [roles-and-access.md](roles-and-access.md): roles, teams, claim codes, data export and deletion, access control.
- [accounts.md](accounts.md): sign-in methods (email, Google, Apple), linking them in Settings, email change by code, accounts without a password, admin attach, Google Cloud setup.
- [data-model.md](data-model.md): Django models and what each stores.
- [screens.md](screens.md): archer and coach screens.
- [arrow-plotting.md](arrow-plotting.md): end-by-end plotting on the face, built-in faces, scoring rules.
- [statistics.md](statistics.md): what is computed and where.
- [evaluations.md](evaluations.md): structured check-ups, ready-made form (#202), sharing, trends.
- [stack.md](stack.md): app, UI and backend stack, builds, languages.
- [offline-sync.md](offline-sync.md): offline logging and idempotent session upload.
- [media-and-video-player.md](media-and-video-player.md): phone-side conversion, storage, frame-by-frame player.
- [video-prototype.md](video-prototype.md): prototype results (#35, #70) and how to repeat them.
- [skeleton-detection.md](skeleton-detection.md): planned MediaPipe worker and form metrics (milestone 5).
- [push-notifications.md](push-notifications.md): what notifies, the device model, FCM over HTTP v1, switches, permission and taps (#26, #27). **implemented, not yet checked with Firebase**
- [hosting-backups-cost.md](hosting-backups-cost.md): Docker layout, backups, mail, push, running cost.
- [ios-without-an-apple-device.md](ios-without-an-apple-device.md): building and testing iOS without a Mac.
- [schedule-and-events.md](schedule-and-events.md): team schedule, training events as labels for sessions, notes and media (#104).
- [session-visibility.md](session-visibility.md): who sees a session (`me` or `coaches`), the shared ordered audience scale, one server filter. **implemented**
- [local-mode.md](local-mode.md): using the app without an account, upload of local data at sign-in, sign-out (#93). **partly implemented (#113, #115), upload planned**
- [session-cards.md](session-cards.md): Training tab as big cards (title, description, place, score, face), the base for the feed (#77). **implemented, not yet checked on a phone**
- [feed.md](feed.md): Start becomes a feed of own and teammates' sessions, tab Du for the profile, level `team`, a second narrower read for teammates (#77). **implemented**
- [competitions.md](competitions.md): tournaments and championships with organizers, judges and archers, per-end confirmation by a target mate or judge (#173). **proposed**
- [thumbs-comments.md](thumbs-comments.md): thumbs up and comments on sessions, on the feed cards and session pages, two new push types, moderation by owner and coaches (#77). **implemented**
- [friends.md](friends.md): find archers by name, mutual friend requests, level `friends` between team and everyone, minors only within their teams (#77). **implemented**
- [person-profile.md](person-profile.md): profile page of a person by relation, level `everyone` on the profile (not in the feed of strangers), strangers read only (#183, #77). **implemented**
- [achievements.md](achievements.md): automatic achievements from logged sessions (counts, first hits, tournaments, streak; on the session in the feed, on the profile and a page of their own), next to the coaches' badges. **implemented**
- [one-profile.md](one-profile.md): one profile page for everyone (Du, coach, team, friends, strangers), sections by rights, equipment level in Settings (#77). **implemented**
- [blocking.md](blocking.md): removing a friend, blocking both ways outside shared teams, list in Settings (#181). **implemented**
- [speech-output.md](speech-output.md): read scores aloud while entering ends, native text-to-speech, one switch in Settings (#179). **implemented**
- [checklists-and-badges.md](checklists-and-badges.md): club checklists ticked by coaches (sections, tick/choice/value items, PDF, offline ticking) and badges with icon and colour (#178, #194). **implemented**
- [homework.md](homework.md): exercises a coach gives archers, once or x times a week, ticked off by the archer, also offline (#177). **implemented**
- [web-coach-tools.md](web-coach-tools.md): coach tools in the browser on app.fletchr.de, a second Vite entry, refresh token in an HttpOnly cookie, checklists (editor, assign to many, grid read only), evaluations (form editor, team table, archer history) and badges (editor, award to many, who has which, take back), team statistics, the checklist PDF, members (table, roles, invites, archers without an account typed or pasted as a list), the schedule (month with a panel, one-offs, weekly trainings, training page read only), coach notes and homework (#196, #203, #194, #206, #209, #205, #204, #207, #177). **implemented**
- [archer-class.md](archer-class.md): the class for the season calculated from date of birth, gender, bow types and association (DSB or World Archery, tables in `shared/archer-classes.json`), DSB sport year from October 1, a coach's class for one season (#230). **implemented**
