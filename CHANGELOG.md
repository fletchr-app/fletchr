# Changelog

What changed in each release. The version number and how a release is made: `specs/steering/releasing.md`.

## 0.40.0 (2026-12-10)

- **Coaches and admins always count as archers**: other coaches of a team always see a coach's sessions and equipment (the session visibility still applies), and coaches appear in the member lists, overview, ranking and agenda. The membership PATCH, the Settings switch and the column `also_shoots` are removed (migration 0031).
- **Refresh tokens survive a lost answer**: a refresh token that was just rotated works once more for two minutes (`RotatedRefresh`, migration 0032; `core/tokens.py`). Before, an answer lost on a network switch left the phone with a revoked token and signed it out for good. A new password, a reset, an account transfer and a logout still end every token at once. The app also stores the new tokens before a refresh returns.
- **Target faces**: data for the WA 80 cm 5-ring and the 40 cm vertical triple face (recurve, compound) in `shared/target-faces.json` and `shared/scoring-vectors.json`.

## 0.39.0 (2026-12-06)

- **Link sign-in methods** (#239, ADR 0013): email/password, Google and Apple can be linked to one account under Settings, Sign-in, with a second proof (the password, or a fresh sign-in with a method already on the account). Any method but the last can be removed; Google and Apple accounts can set a password. Every email change is confirmed by a code mailed to the new address, and a notice mail goes out on every change. The password is asked for in one dialog. Server: `POST /api/me/identities/`, `/api/me/identities/<provider>/remove/`, `/api/me/password/set/`, `/api/me/email/confirm/`, `pending_email` in `/api/me/`; one identity per provider (migration 0028). Not yet tried on a phone.
- **Default visibility of new archers** (#232): new accounts share training and equipment with `friends`; a date of birth under 18 keeps a default the archer did not choose at `coaches`. Profiles without an account start at `coaches`. Existing values are kept; adults whose levels are both still `coaches` are asked once per phone whether to share with team and friends.
- **Archer class** (#230): the class for the current season, calculated by the server from date of birth, gender, bow types and association: the DSB table (sport year from October 1, numbers per bow type) for archers with a DSB association, World Archery for everybody else. Shown on the profile under "For competitions" and in the members table of the browser; the archer and the coaches of their teams see it. A coach can set another class for one season. Server: `archer_class` in `details` and `/api/me/`, `/api/teams/<id>/members/<user_id>/class/`, model `ClassOverride`, tables in `shared/archer-classes.json`; in claim, account transfer and data export. Privacy texts updated.
- **Photo tiles** on an archer's page are labelled Photo or Video.
- **Sheet for a new note on a photo or clip**: as tall as its content instead of a fixed 27 % of the screen; on the iPhone the save button was cut off by the home indicator. Also in local mode.
- **iPhone app tried on a phone**: push notifications (delivered through Apple's production push service, locked screen and background), the calendar, recording and choosing videos (portrait, landscape, slow motion) work on Tim's iPhone with 0.38.0 from TestFlight.

## 0.38.0 (2026-12-05)

- **iPhone app: videos**: record a video or choose one from the gallery; the iPhone converts it like the Android phone does (720p, every frame kept, a keyframe every 10 frames, no location) so the frame player can step through it. Slow motion is treated as a normal clip for now. Written without a Mac, the converter is checked by a macOS job in CI; not yet tried on an iPhone.
- **iPhone app: push notifications**: the same switches as on Android (Settings, Notifications); the server sends through Apple's push service (APNs) directly, no Firebase. Needs the APNs key on the server (`DJANGO_APNS_KEY_FILE`, `DJANGO_APNS_KEY_ID`, see `SELFHOSTING.md`); without it the server skips iPhones. Written from the plugin's source, not yet tried on an iPhone.
- **iPhone app: trainings in the phone's calendar**: the switch in Settings now works on iOS as on Android (a calendar "Fletchr" with the trainings and events, reminder choice). It is made in the local calendar source, or in iCloud when the iPhone has no local one, then it shows on the person's other Apple devices too. Written from the plugin's source, not yet tried on an iPhone.
- **Server update: old images are removed**: `deploy/update.sh` removes the older server images and the build cache after a successful update and keeps the new version and the one before it (every release left about 300 MB behind, 45 images had filled 7 GB on the official server). Operators: nothing to do.

## 0.37.2 (2026-12-04)

- **iPhone app: calendar texts and iPhone only**: Apple refused the TestFlight build 0.37.1 (ITMS-90683): the calendar plugin needs purpose texts in `Info.plist` (`NSCalendarsUsageDescription`, `NSCalendarsWriteOnlyAccessUsageDescription`, `NSCalendarsFullAccessUsageDescription`), now added. The app is built for iPhone only (no iPad build, no iPad screenshots for the store). No change to the server or the Android build.

## 0.37.1 (2026-12-04)

- **iPhone app: signing in the release build**: the first TestFlight upload (0.37.0) failed because the signing settings reached the Swift packages; they now apply to the app target only (`release-ios.yml`). No change to the app, the server or the Android build.

## 0.37.0 (2026-12-04)

- **Sign in with Apple** (iPhone): on the sign-in and registration screens of the iPhone app, for accounts at the official server. Like Google it signs in to an existing Apple identity and registers a new account only with an invite or claim code; an address that already has an account is not merged (ADR 0005, an admin connects it). Apple sends the name on the first sign-in only: it is used for a new account, else the name typed on the registration screen, else the app asks right after. Export, "delete my data" and "delete account" ask for Apple instead of a password, and deleting the account also revokes the app's access to the Apple ID.
- **Server: Sign in with Apple**: `POST /api/auth/apple/` (identity token checked against Apple's keys, issuer, bundle ID, expiry and the nonce), `/api/health/` says `apple`, the sign-in texts name the provider. Off until `DJANGO_APPLE_CLIENT_ID` is set; the revoke on deletion needs `DJANGO_APPLE_TEAM_ID`, `DJANGO_APPLE_KEY_ID` and `DJANGO_APPLE_KEY_FILE` (`deploy/.env.prod.example`). `DJANGO_CORS_ORIGINS` needs `capacitor://localhost` for the iPhone app.
- **iPhone app, first builds**: the iOS project, a simulator build in CI and `release-ios.yml`, which signs the app and uploads it to TestFlight with every release tag (`specs/plans/2026-12-04-ios-build.md`). Google sign-in and video recording stay on Android until their iPhone parts exist.

## 0.36.0 (2026-12-03)

- **The team's club** (#229, part 2): a team admin sets the team's club (app: team screen; browser: members page), searched like a row's club; the others see it there. The first club gives every archer of the team a membership row with it, and archers who join later (with a code, or added without an account) get one too; the association is filled in when the club has exactly one. When the admin changes the club, Fletchr lists the archers who still have the old one (all ticked; not those whose other team still has it) and moves the ticked ones' rows to the new club, association and licence number unchanged; archers with an account get a notification (setting "Codes used and the team club"). Taking the club away changes no row. A merge in the Django admin moves teams too, without a notification; a confirmed club of a team cannot be deleted. Server: `club` on teams, `club_id` and `move` in `PATCH /api/teams/{id}/`, `GET /api/teams/{id}/club-holders/`, push type `club`.
- **Clubs** (#229, part 1): each membership row gets a club, chosen from a list on the server (search by name or town; umlauts, missing accents and small typos are forgiven). A missing club is added with name, country, town and, if known, its associations; similar names come first ("Did you mean ...?"), and the same club is never added twice. A new club is found only by the person who added it and their teammates until it is confirmed in the Django admin (confirm, rename, merge, delete); `DJANGO_CLUBS_CONFIRMED_AT_ONCE=1` skips that on small servers. Choosing a club fills in its association when it has one, or offers its associations to pick from. The club shows on the profile page for whoever sees the archer's name; association and licence number stay with the archer and their coaches. In the members table of the browser and in the forms for archers without an account too. Server: model `Club`, `club` in the membership rows (unique per person, association and club), `GET/POST /api/clubs/`, `clubs` on `/api/people/{id}/`, the country list in `shared/countries.json`; in claim, account transfer and data export. Privacy texts updated.
- **Details for competitions** (#228): in Settings, Account an archer enters their associations with the licence number (several, for example a DSB state association and the DFBV; the 20 state associations, DSB, DFBV, DBSV, World Archery, other), the bow types they compete with (first suggested from their active bows), gender and draw length (cm or inches by the profile's units, stored in inches). The profile page shows them to the archer and their coaches (a section "For competitions"; the draw length in the line with hand and eye, and in the forms next to them). Coaches fill them in for an archer without an account (app and browser) and see them read only for an archer with an account (profile, members table in the browser). Nobody else sees them, whatever the profile visibility. Taking over a profile with a code now keeps what the coach entered in the account's empty fields, hand, eye and date of birth included (they were lost before). The bow's draw weight is labelled "on the fingers". Server: model `Affiliation`, profile fields `bow_types`, `gender`, `draw_length`, `details` on the member list and `/api/archers/{id}/` (null for other viewers), the association list in `shared/associations.json`; in the data export and the account transfer. Privacy texts updated.
- **Homework** (#177): coaches give archers exercises, to do once or on x days a week until a date, with a text and a link, to one archer (their page) or several (team page). The archer sees what is open on Start and on their profile and ticks it off, with a comment or for an earlier day; the coach sees who has done it, changes or withdraws it, and ticks for archers without an account. Giving and ticking work offline. New notification with its own switch. Only the archer and the coaches of the team see it; in the data export and the account transfer. Server: new app `homework` (`/api/homework/`), profile field `push_homework`. Privacy texts updated.
- **Achievements: a short celebration** (#233): the window for new achievements is fullscreen with large marks, which pop in one after another with a burst behind them; with reduced motion they are just there. The marks no longer vanish while the window closes.
- **A new badge is celebrated** (#234): a tap on the notification about a new badge opens a fullscreen window with the badge, its description and who awarded it, with the same animation as new achievements.
- **Coach tools in the browser: homework** (#177): a "Homework" area per team. Give homework to several archers at once, see who has done it (week by week when it repeats, with the comments), change it for everyone, withdraw it from one archer or all. Ticking off stays in the app. No server change.
- **Coach tools in the browser: coach notes** (#207): a "Coach notes" area per team. Choose an archer to read the notes about them, newest first, filtered by session or days; write a note, change or delete one with the same rights as in the app.

## 0.35.0 (2026-12-02)

- **Coach tools in the browser: sign in with Google** (#223): where the server offers Google sign-in, the browser's sign-in page shows Google's button, so coaches whose account was made with Google (and has no password) can use the browser tools. Sign-in only: a Google account without a Fletchr account is sent to the app to register. Server: `POST /api/auth/google/` keeps the refresh token in the HttpOnly cookie with `X-Fletchr-Client: web`, as the other token routes do; `GET /api/health/` says `google_client_id`; with Google sign-in on, the pages under `/web/` allow Google's sign-in script and popup (policy, opener policy, referrer policy). The Google project needs the browser's origins (accounts.md). Self-hosted servers: no change.

- **Coach tools in the browser: text can be selected** (#225): names, dates and table contents can be selected and copied with the mouse again. The phone app keeps its behaviour.

## 0.34.0 (2026-12-02)

- **Coach tools in the browser: schedule** (#204): a "Schedule" area per team. The month with every training written in its day (competitions and camps coloured, cancelled ones struck through, a camp on each of its days). A click on a training opens it on the right: open its page, move it, cancel it or take that back; a one-off is changed in full or deleted. A click on a free spot of a day adds a competition, camp or extra training there. The weekly trainings as a table with a form; when later trainings are in use, new times apply "from this day" as in the app. The training page shows who took part and the notes, photos and videos of it, read only. Server: the page policy of the browser tools allows photos and videos from the S3 bucket when one is set.

- **Coach tools in the browser: members** (#205): a "Members" area per team. The members as a table; admins change roles in the row and remove members, both after a question, and manage invites (create, copy the text, cancel). Every coach adds archers without an account, one name after the other with Enter or as a pasted list (names already in the team and doubles are left out), and edits them (name, date of birth, hand, eye), makes a handover code or deletes them. An archer without an account can no longer be removed from the team, in the app either: removed, nobody could see the profile or its sessions any more; it is deleted instead. Server: the member answer carries date of birth, hand and eye of such a profile; removing one answers 409.

- **A PDF on a checklist** (#178, #209): coaches put the team's own PDF (a beginners' booklet, a handout) on a checklist template, in the app and in the browser: upload, replace, remove. A list takes the template's PDF when it is assigned and keeps it when the template gets another one. The archer and the coach open it from the list in the phone's PDF viewer; after the first time it opens without a connection. In the browser the name opens the PDF in a new tab. At most 10 MB, PDFs only; a file nothing uses any more is deleted. Server: `POST`/`DELETE /api/checklist-templates/<id>/pdf/`, `GET /api/checklist-documents/<id>/file/`, `pdf` on templates and lists. New Capacitor plugin `@capawesome-team/capacitor-file-opener`: a new APK is needed.

- **Coach tools in the browser: team statistics** (#206): a "Statistics" area per team. A table of the archers with their last session, the arrows in the period (4, 12, 26 or 52 weeks) and the arrows of each week, so a week without training stands out. With the team's ranking switch also the averages on one face and distance side by side, week by week, as a table and as a chart with one line per archer (a click picks one). A click on a name opens the archer's statistics as in the app. Server: `GET /api/teams/<id>/stats/` (coaches of the team, the same sessions as in the app, averages only with the switch). The score and group charts of the app take the units as a parameter now; the phone screen looks as before.

- **Coach tools in the browser: badges** (#194): a "Badges" area per team. Coaches make, edit and delete badges (same icons and colours as the app), award a badge to many archers at once (who has it already is shown with the date; failures can be tried again) and read a table of who has which badge. A badge can be taken back on the award page or in the table, after a question. The checklist editor in the browser can now choose the badge a complete list offers (it only kept it before). The fields of a badge are a shared component (`BadgeFields`); the phone screen looks as before. No server change.

- **Achievements** (#213): Fletchr awards achievements on its own for sessions (1 to 250), arrows (1,000 to 25,000), the first gold, 10 and X on WA faces, competitions (1, 10; sessions of type "Competition") and a streak (30 to 365 days without a break of more than 7 days). Each is a mark (shield, hexagon, star, trophy, flame) coloured by its step. New ones show in a window once the server has them; they show on the session in the feed and on its page, as small marks on the profile, and on a page of their own with the progress towards the next ones. Old sessions earn theirs silently at the update. Visible to whoever may open the profile or see the session; in the data export, deleted with the account.

- **Badges** (#194): coaches make badges for their team (name, short description, one of 30 icons, one of 8 colours) on the team page and award them on an archer's page; a tap on a badge shows who awarded it when, and a coach takes it back from there. Badges show on the profile (for everyone who may open it) and as small marks next to the name in the roster, the member list and the coach overview. A checklist can name a badge: when every item of a list is answered, the list offers to award it. The archer gets a push (new switch "Badges from my coaches"). In the data export, moved with an account transfer. Server: `/api/teams/<id>/badges/`, `/api/badges/<id>/`, `/api/badges/<id>/awards/<user>/`, `/api/people/<id>/awardable-badges/`; `badges` in the person, member, roster and overview answers; `badge` on checklist templates.

- **Ready-made checklists and forms** (#202): "New checklist" and "New form" (app and browser) start empty or from one that ships with Fletchr: a beginners' course in six lessons (safety rules, the shot, bow, arrows and equipment, tournaments, the range) and the shooting technique form. Pick one, change it, save it as your team's own. **New teams start without an evaluation form**; teams that have the shooting technique form keep it. Server: `GET /api/checklist-starters/`, `GET /api/evaluation-starters/`.

- **Fix: coaches open the profiles of archers without an account again.** Since 0.32.0 such a profile said "You cannot see this profile" and its trainings could not be loaded: these profiles are never active (nobody signs in as them), and the profile page only let active accounts through. A deactivated account stays closed.

- **Coach tools in the browser: evaluations** (#203): coaches create and edit evaluation forms at the desk (groups on the left, criteria on the right; Enter in a criterion adds the next one, leaving with unsaved changes asks; a form with evaluations cannot be deleted, as in the app), read a team table per form (each archer's latest coach evaluation, criteria grouped, with date and average) and an archer's history with that form (all coach evaluations side by side, with comment and goals). Rating stays in the app; self-assessments are not shown in the browser yet. Server: `GET /api/evaluations/?template=` (every version of a form). The phone is unchanged.

- **Coach tools in the browser: checklists** (#196, second part): coaches create and edit checklists at the desk (sections on the left, items on the right; Enter in an item adds the next one, leaving with unsaved changes asks), assign a checklist to many archers at once (archers with an open list of it are marked; failures can be tried again) and read the overview of a checklist grouped by section, with answers as text. The template editor and the overview are now shared components (`ChecklistTemplateEditor`, `ChecklistGrid`); the phone screens look and work as before. No server change.

- **Coach tools in the browser, first part** (#196): `https://<server>/web/` signs coaches in with email and password and lists the checklists of the teams they coach. Its own build (`npm run build-web`, `web.html`, `src/web/`) without any phone plugin, built into the Django image and served by Django with a strict Content Security Policy. In the browser the refresh token is an HttpOnly cookie (header `X-Fletchr-Client: web` on `/api/token/...`), the access token stays in memory; the phone app is unchanged. `/` on the server now leads to `/web/`.

- **Checklists without a connection** (#178, second stage): coaches tick items, pick or type answers, write section texts, finish a list and assign a new one at the range without reception. The phone keeps the lists you may read and the checklists of your teams; changes wait on the phone (a tick shows "not uploaded yet") and go up once there is a connection, shown in the upload banner. Ticking an item again before the upload sends only the last answer. Removing a list, editing checklists and the team overview stay online. Server: `GET /api/checklists/?updated_after=`, `GET /api/checklist-templates/` (all teams you coach), `GET /api/gone/?kind=checklist`; writes to a deleted list answer 410. Migration in `core`.

- **Team page for coaches**: the Team tab shows one team at a time (chips at the top pick another, the choice is kept on the phone) as one page with sections, like a profile: the archers, the next trainings, the checklists, the evaluation forms with Evaluations in the team, and the coaches, each with a plus or an arrow. The menu with three dots is gone. The weekly trainings moved from the members page to the schedule; the members page keeps members, invites, the name and leaving.

- **Checklists** (#178, first stage): coaches build checklists for their team under Team, Checklists (sections, items to tick off, a choice or a value to fill in, items that are the dominant eye or bow hand of the profile) and assign them on an archer's page; an archer can have several. On the list, coaches tick items (each shows who and when), pick or type answers, and write per section "Remarks" and "Work on"; the archer reads their lists under You. An overview per checklist shows archers × items for a course group. A list keeps the version it was assigned with. Online only for now; ticking without a connection, a PDF on the checklist and badges come next. Data export has your checklists; privacy policy updated. Server: new app `checklists`, `GET`/`POST /api/teams/<id>/checklist-templates/`, `GET`/`PUT`/`DELETE /api/checklist-templates/<id>/`, `GET /api/checklists/?archer=&template=`, `GET`/`PUT`/`PATCH`/`DELETE /api/checklists/<uid>/`, `PUT /api/checklists/<uid>/entries/<item>/`, `PUT /api/checklists/<uid>/notes/<section>/`. Migration in `checklists`.

## 0.33.0 (2026-11-30)

- **Read scores aloud** (#179): new switch in Settings, Training (off by default, on this phone only). While you enter an end, the phone says each arrow once it is set ("9", "X", "miss") and, on confirm, the end and the session total. Uses the phone's text-to-speech (works offline with an installed voice) on the media volume. New Capacitor plugin `@capacitor-community/text-to-speech`: needs `npx cap sync android` and a new APK.

## 0.32.0 (2026-11-30)

- **Sessions show once finished** (#186): teammates, friends and everyone else see a session (in the feed, on the profile, its page, photos, thumbs up and comments) only once it is finished, or 4 hours after its start; coaches still follow it live. Reopening hides it again until it is finished. The app now ends a session left open for more than 4 hours by itself, at 4 hours after its start.
- **Push on the local stack** (development): `deploy/docker-compose.yml` passes `DJANGO_FCM_CREDENTIALS` and mounts `deploy/secrets/`, as the production file does, so a key there turns push on for testing with the Dev app (`deploy/.env.example`). Create `deploy/secrets/` before the next start, otherwise Docker creates it owned by root.
- **Push for friend requests** (#180): a notification when someone sends you a friend request (at most once a day from the same person) and when someone accepts yours; a tap opens Friends or the new friend's profile. Generic text, no names. Own switch **Friend requests** in Settings and its own Android channel. Privacy policy updated. Server: `push_friends` in the profile, push types `friend_request` and `friend_accepted`. Migrations in `core` and `push`.
- **Removing friends and blocking** (#181): on a person's profile, **Remove friend** ends a friendship (either side) and **Block** hides the two of you from each other outside shared teams: no profile, no search, no requests, no sessions at any level, no equipment, and their thumbs up and comments under other people's sessions are hidden. Inside a shared team nothing changes. Nobody is told; coaches do not see blocks. Settings, Blocked people lifts a block. Strangers still only read sessions shared with Everyone. Data export has the blocks you made; privacy policy updated. Server: `DELETE /api/friends/requests/<id>/` also ends a friendship, `PUT`/`DELETE /api/people/<id>/block/`, `GET /api/blocks/`, `blocked` and `can_block` in `GET /api/people/<id>/`. Migration in `core`.
- **One profile page** (#77): your own profile (You), an archer you coach and anyone else now share one page; what it shows depends on what you may see. Everyone gets the newest session as a card with thumbs up and comments, and photos of sessions they can read. Coaches now also get the friend buttons and thumbs up and comments on the card; statistics, evaluations, coach notes, hand, eye, age and the archer menu stay theirs. New setting **Equipment is seen by** (default: coaches, as before): your bows and arrows on your profile and the equipment on your shared sessions; under 18 at most friends. Privacy policy updated. Server: `equipment_visibility` in the profile, `equipment` in `GET /api/people/<id>/`, the coach read in `GET /api/people/<id>/sessions/`, `GET /api/media/?owner=` includes public sessions. Migration in `core`.
- **Profiles and "Everyone"** (#183, #77): a tap on a name in the Friends screen, on the head of a feed card, on a comment author or in the team roster opens that person's profile: name, picture, where you stand (with the friend request buttons) and the sessions they share with you, as cards. A coach of the archer still gets the coach view. Sessions (and the default in Settings) can now be shared with **Everyone**: they show on your profile to everyone on the server who can open it (everyone, if your name is set to Everyone in Settings; otherwise team and friends), never in the feed of strangers. Strangers read such a session, its photos and comments, but give no thumbs up and write no comments until blocking exists (#181). Not for archers under 18. Privacy policy updated. Server: `GET /api/people/<id>/`, `GET /api/people/<id>/sessions/`, level `everyone` accepted, `can_react` on `GET /api/sessions/<id>/thumbs/`, `author_id` on comments. No migrations.
- **Friends** (#77): find archers by name (from You, menu, Friends) and send a friend request; a friendship needs the other person to accept. Friends see your name and picture, and sessions you share with the new level **Team and friends** (after My team, for a session and for the default), in their feed with thumbs up and comments. You are found by people outside your teams only when your name and picture are set to the new choice **Everyone** in Settings. Under 18: never found by strangers, friends only within your teams. Start shows a line while friend requests wait. Who sees a session is now a select box on the session notes screen (four chips wrapped). Select lists say "Abbrechen" instead of "Cancel" in German. Removing a friend and blocking (#181) and a push for requests (#180) come later. Data export has friendships; privacy policy updated. Server: `GET /api/people/?q=`, `GET /api/friends/`, `POST /api/friends/requests/`, `POST /api/friends/requests/<id>/accept/`, `DELETE /api/friends/requests/<id>/`, level `friends`, profile level `everyone`. Migrations in `core`, `training`, `media`.
- **Thumbs up and comments** (#77): whoever sees a session (you, your coaches, your team when it is shared with the team) can give it a thumbs up and comment on it, your own sessions included. The cards in the feed and in the list of your sessions show the thumb button with the count, the number of comments and the latest comment; the session page lists who gave a thumbs up and all comments. Comments are deleted by their author, the archer and the archer's coaches, not edited. Online only. Two new notifications (thumbs up, comments) with their own switches in Settings. Data export has the comments and thumbs up in both directions; deleting an account deletes its comments and thumbs up. Privacy policy updated. Server: `PUT`/`DELETE /api/sessions/<id>/thumb/`, `GET /api/sessions/<id>/thumbs/`, `GET`/`POST /api/sessions/<id>/comments/`, `DELETE /api/comments/<id>/`, `GET /api/me/social/`, `social` on feed items. Two new migrations (`core`, `training`).
- **Feed on Start** (#77): Start shows your own sessions and the sessions your teammates shared with the team, as cards, newest first. Pull down to refresh, a round plus button starts a new session. Offline it shows your own sessions only. Teammates' sessions open their page without what the archer wrote for themselves and their coaches (weather, ratings, goals, notes, equipment); photos and videos are shown, not those of an archer under 18 without consent on record, and not their captions. Server: `GET /api/feed/` (cursor pages), `GET /api/sessions/<id>/` answers teammates with those fields empty.
- **Who sees a session: Team** (#77): next to Only me and Coaches a session (and the default in Settings) can be shared with the team. The toggle on the session notes screen became a choice of three. Everyone in your teams sees it in their feed, your coaches still see everything. A session is left out of the feed while you hide your name from the team. "Everyone" is not offered yet.
- **End labels translated**: the ends on a session page said "End 3" in German too.
- **Tabs**: Start (the feed), Statistics, Team, You (your profile, formerly Start), Settings. The Training tab is gone; the list of all your sessions opens from You.
- **Session cards**: the list of your sessions shows cards with title, description, place, score of the best possible and the face with the most arrows. Sessions have a title and a description (session notes screen); the session page shows them at the top. One new migration (`training`).

## 0.31.0 (2026-11-27)

- **Ends one after the other**: confirming a new end saves it and opens the next one on the same screen, with the same distance, face and arrows per end; the session page no longer appears in between. The back arrow leads to the session page (also when the session was just started, which used to lead back to the new training screen).
- **Back and next on the end screen** (#172): arrow buttons at the bottom step through the ends of the session; a new end comes after the last one, and there Next is replaced by Confirm. An existing end has Undo, Delete and Save at the top, as icons: Undo and Save are enabled only after a change and stay on the screen, Delete asks first. Unsaved arrows are dropped only after asking.
- **Session page while shooting**: it scrolls and shows the plots and the list of ends (tap to edit). Finish and New end are icon buttons fixed to the bottom edge; Finish asks first and stays on the session, which then shows its summary. The separate "All ends" screen and its delete button are gone; deleting a session stays in the menu.
- **Buttons at the bottom**: "Start training" on the Training tab and the start button of a new training are fixed to the bottom edge; the error of the new training screen shows above its button.
- **What's new**: after an update the app shows once what changed since the version seen last (all skipped versions), and under Settings, "What's new". Not on a fresh install. The texts are in `src/locales/whats-new.ts`, a release adds its entry (`specs/steering/releasing.md`).
- **Tall faces** (#171): on a face with 3 spots on top of each other, a touch beside the face places an arrow too (the touch area was only as wide as the face).

## 0.30.0 (2026-11-23)

- **Change the equipment of a finished session**: "Change equipment" in the session menu (⋮) opens bow and arrow set with Save, no reopening needed. Also for volume and technique sessions; not for a session logged for another archer.
- **Change setup during a session**: the screen is now called "Change setup" instead of "New end", and "Save equipment only" goes back without starting an end. Distance and face still only go with the next end.

## 0.29.0 (2026-11-23)

- **Limits on who gets in** (server): `DJANGO_TEAM_CREATION_OPEN=0` lets only superusers and accounts with "Can create teams" (Django admin, User) create teams; the app hides "Create a team" for everybody else. `DJANGO_MAX_TEAM_MEMBERS` caps the members per team (invites and profiles without an account), `DJANGO_MAX_ACCOUNTS` the accounts on the server. All off by default, so nothing changes until you set them. One new migration (`core`).

## 0.28.0 (2026-11-18)

- **Upload limit per person** (server): what a person uploads (photos, videos and previews) is capped at 100 MB by default (`DJANGO_MEDIA_QUOTA_MB`, was 2048 per archer). It now counts on who uploads, not on whose clip it is. An admin can set another limit for one person (Django admin, Profile, "Media quota mb"). Settings shows how much is used. **People who have more than 100 MB already keep it, but cannot upload more**: raise `DJANGO_MEDIA_QUOTA_MB` before updating if that is not wanted. One new migration (`core`).
- **Swiping in the player**: the picture follows the finger with the next and previous one beside it, across photos and clips. The event page opens the player with its own pictures, and the local view (no account) swipes through the photos on the phone too. The prev/next buttons are gone.
- **One menu button over the picture** (lower right): draw, notes (a list with icons to change the drawing, edit and delete) and add note (a small sheet). The notes of other people stay visible while you draw.
- **Drawing**: colour (a round button with the current colour) and tools (a menu with line, angle, circle, move and Skeleton) sit over the top right of the picture; undo, cancel and done are round buttons over the lower right, so the picture no longer moves. Touching the picture while drawing magnifies it around the drawn point (as on the target face), in addition to pinch and pan.
- **Privacy pages** say that media files are kept in IONOS object storage.

## 0.27.0 (2026-11-17)

- **Photos and videos in an S3 bucket** (optional, server only): with `DJANGO_S3_BUCKET` set, the server keeps photos, videos and profile pictures in a private S3-compatible bucket instead of on its disk. It still checks who may see a file, then sends the app to a link that works for 5 minutes. Nothing changes without the setting. Setup, the CORS rule the bucket needs and what it means for backups are in `SELFHOSTING.md` (section 3) and `specs/adrs/0011-media-in-s3.md`. Existing files are not moved by the server.
- **Skeleton on a photo or a frame** (#50): a Skeleton button in the drawing toolbar finds the body in the picture on the phone (MediaPipe Pose Landmarker, nothing is sent anywhere) and adds it to the drawing as lines. Move takes every point at the same place along, and a new angle point snaps to an existing point. Dragging is fast again.
- **Pinch zoom and pan** (#50): two fingers pinch and pan a picture in the player and in the local photo view, a double tap magnifies it or shows it whole, and a "1x" button resets. The automatic 3x zoom while drawing is gone: Move keeps the point under the finger and the picture still.
- **Swiping from Home**: the latest-pictures tiles on Home open the player so that the next picture is a swipe away.
- **No empty sessions on the server**: a session that is started and left again (to change the equipment) is no longer uploaded and deleted a minute later. It goes up with its first end or volume entry, or when finished.

## 0.26.0 (2026-11-07)

- **Evaluations work without a connection** (#84): fill in an evaluation (yours, or for an archer you coach) with no signal. It is saved on the phone, also when the app is closed meanwhile, and goes up by itself when the connection is back. A change to an evaluation you can read works the same way; the evaluations about you and by you can be read offline. If someone deleted the evaluation meanwhile, it stays on the phone as failed and can be sent again as a new one. Needs the new server (0.26.0): an older one keeps the online form.
- **Nothing is lost silently offline** (#84): a change to a training's own fields (notes, times, type) made offline is kept when the training was deleted elsewhere, and you are asked what to do, as for results. Before, it was dropped without a word.
- **Pulls on reconnect, with an overlap** (#84): photos, notes and evaluations are fetched again when the connection returns, not only when the app comes to the front, and every pull asks from a minute before the last change it saw, so a change that was written to the server late is not missed.
- **Team members and own statistics offline** (#84): the team tab shows who is in your teams from the copy on the phone, and your own statistics and heatmap are computed from the trainings on the phone when the server cannot be reached.
- **Faster previous and next on photos** (#159): the player loads the photos next to the one on show ahead of time, so swiping does not wait for the download.

## 0.25.0 (2026-11-07)

- **Who sees a photo or video** (#150): in the full-screen view you can change at any time whether your coaches see a photo or video that is in no session. A clip you set yourself keeps its choice, also after a change in Settings.
- **Photo and video screens use icons** (#157): in the player and in the viewer of the photo grid, who sees it (eye), move into a training and delete are icons in the app bar instead of big buttons, so the picture gets more room. The player has the "who sees this" choice now too, and deleting asks first.
- **Deleting a training deletes its notes** (#154): the notes written on the training and its ends, and still on the device, go with it instead of staying behind unseen. Notes on a photo stay with the photo.
- **Drawing zooms the whole picture** (#163): while a finger is down on a photo or frame, the picture is magnified 3x around a cross that sits above the finger, like when an arrow is placed on the target. The small round loupe is gone.
- **One screen for photos and clips** (#159): a photo in the photo grid opens in the player now, like a clip. Swipe left or right on the picture for the next or previous one, photos and clips. The old swipe viewer is gone. A photo that failed while it was prepared shows its error and can be deleted from the grid. An upload error shows in the player. Offline, a photo the phone did not keep shows its preview with a small cloud-off mark. When you choose a frame for an evaluation, photos are dimmed.
- **Deleted photo gone from Home at once** (#165): after you delete a photo or clip in the player, its tile on Home goes away right away instead of staying until the app is reopened.
- **A photo as evidence in an evaluation** (#161): for a criterion you can link a photo of the archer, not only a frame of a clip. In the photo grid, photos are no longer dimmed when you choose. Needs the new server.
- **Backup screen** (#150): the line "On this phone" counts equipment too (bows and arrow sets are in the backup file).

## 0.24.0 (2026-11-06)

- **Start page is your profile** (#143): Home shows the same profile a coach sees of an archer, for yourself. Sessions, equipment, photos and the arrow numbers come from the phone first, so it works offline and without an account. The server adds the picture, evaluations, goals, the latest coach note and your teams.
- **Notes with only a drawing** (#144): a drawing on a photo or a video frame needs no text. Lists show "Drawing" for a note without text. Needs the new server.
- **Server not reachable**: when you are signed in and the server does not answer, a red line says so. Tap it to see what waits to upload.
- **New session starts at the current time again** after a session was started (#93).
- **Team schedule offline** (#104, phase 6): your teams, their trainings from a month back to three months ahead and the members of the teams you coach are kept on the phone. Without a connection the Team tab lists your teams, the new session form, "Change" on a session, the note form and the photo upload still suggest the training, and the agenda opens read only with "Saved on this phone, as of <time>" (changes still need a connection). A coach can write a note about an archer of their team offline. Sessions backdated up to a month now get their training suggested online too. The copy is pulled on sign-in, when the app comes back and when the connection returns, and removed on sign-out.
- **A link the server refuses** (the archer left the team, or the training's slot ended since the phone saw it): a note now goes up without the link, like a session or a photo, instead of staying failed. The server answers a date that is no longer a training on `event` (and still on `date`), so this also works for apps already out.
- Server and app, no migration.

## 0.23.0 (2026-11-04)

- **Archer page as a profile**: for a coach, the page of an archer shows the picture as a cover (initials without one) and the name in the app bar, then equipment, latest training, latest evaluation, arrows this week, month and in total, the latest photos and the latest coach note. Each section has a plus for a new entry and an arrow to the rest, both only where they make sense. The buttons are gone: the rest is in a three-dot menu (open a session, change the picture, video consent, and for an archer without an account edit details, link, rename, delete). All trainings and the coach notes have their own pages. The plus of the photos opens the choice of the source on the media page.
- **A photo a coach adds for an archer**: when the archer's training is private, the server saved the photo but then refused the coach to see it (500, then 404 on every retry), so the upload stayed stuck. Whoever uploads a photo or clip now always sees it.
- **Notes on a photo that is still waiting**: a coach can write a note or draw on a photo of an archer before it is uploaded; it goes up after the photo.
- Server and app, no migration. An older server keeps the upload stuck for coaches of private archers, and the app shows the "server is older" note.

## 0.22.0 (2026-11-04)

- **Session page split in two**: a session with ends that is being shot keeps one screen (plot, new end, finish). A finished one is a scrollable summary: figures, points per end, arrows per ring, first half against second half, the plot with group figures, notes and ratings, and the list of ends. Photos and notes are icons in the app bar; changing the setup, session notes, all ends, reopening and deleting are in a three-dot menu. Deleting asks in a dialog.
- **Coaches see an archer's equipment**: the archer's page has an Equipment button with their bows and arrow sets (read-only).
- **Team tab for coaches**: the archers show their pictures, or their initials in a circle. The buttons next to the team name are now a three-dot menu on its right.
- **Deleting a bow or arrow set**: a setup that no session uses no longer blocks it. Before, the server said "used in a training" for gear that was only picked once.
- App and server, no migration. The server gives the overview an `avatar_url`, so an older app simply shows no pictures.

## 0.21.0 (2026-11-03)

- **Upload status list**: when more than one kind of item is waiting (sessions, photos, equipment, notes), the sync banner links to a list (Upload status) with the count per kind, the errors, and the conflicts.
- **Deleting a session in the admin**: it now leaves the same tombstone as deleting it through the API. Before, a phone with a change waiting uploaded the session again as an empty shell.
- App and server, no migration.

## 0.20.1 (2026-11-03)

- **A session deleted on the server keeps its unsent results**: when the server deleted a session while results of it were still waiting on the phone, hearing it twice (from the list of deleted sessions and from the refused upload) dropped the kept session and its results. The session now stays, with the banner to keep it as a new one or discard it.
- **Share toggle**: it is only in Settings now, no longer on the Team tab.
- App only, no server change and no migration.

## 0.20.0 (2026-11-02)

- **Coaches link their own sessions to a team training**: a coach or admin who does not share their training could not link their own session, photo or note to a training of the team; the session then stayed stuck in the upload banner. Any member of a team may now link their own entries to its trainings. Linking adds no visibility: other coaches still see the session only if you share your training.
- **A refused link no longer blocks the upload**: when the server refuses the link to a training, the app uploads the session without it.
- **Hint and toggle**: the picker tells a coach who does not share that other coaches only see the session if they share, and the sharing switch is now also in Settings.
- **Releases**: the Play upload is skipped when a release changes nothing in the app (`specs/steering/releasing.md`).
- No migration. Phones on 0.19.2 upload the stuck sessions with "Try again" once the server is updated.

## 0.19.2 (2026-11-01)

- **Releases reach the closed test**: the release workflow now uploads each version to the internal track and to the closed test in one step. No change in the app or the server.

## 0.19.1 (2026-11-01)

- **Deleting your account leaves the screen**: after "Delete my account" the app stayed on the "Your data" screen, although the account was gone and you were signed out. It now goes back to the start screen.

## 0.19.0 (2026-11-01)

- **Every account has a name** (#140): the profile no longer accepts an empty name, and accounts that had none get the part of their email before the `@` (what a new Google account gets too; change it in the profile). Where a name is missing anyway, screens show that part and never the whole address, so archers no longer see a coach's email in a note, evaluation or session. One migration (`core/0013`).

- **Team list for archers** (#80): the Team tab shows for everybody with an account. Archers see the people in their team (name, role, picture) and the schedule. Who sees your name and picture is a setting (Settings, "My name and picture are seen by": My team, My coaches or Only me). The default is My team, so after the update the members of your teams see your name and picture unless you change it. Archers no longer see the email addresses of coaches and admins. New endpoint `/api/teams/<id>/roster/`, one migration (`core/0012`). Old apps keep working; they show no Team tab to archers and no setting.

## 0.18.1 (2026-11-01)

- **Notifications are switched on in Settings** (#27): Settings has a switch "Notifications on this phone". Android asks for the permission when you turn it on, and nothing asks before. The explanation on Home is gone. The switches for notes, evaluations and used codes show while the main switch is on. A phone that allowed notifications in 0.18.0 keeps them.

- **Fixes**: a phone that registered for notifications twice at once could fail with "database is locked", and the server now waits for the write lock instead (this applies to all writes). A refusal by Firebase says why in the server log.

## 0.18.0 (2026-11-01)

- **Push notifications, Android** (#26, #27): a notification tells you when a coach shares a note or an evaluation with you, and a coach hears when someone uses an invite or claim code they made. The text is general ("New note from your coach"), never the note itself or a name. Tapping it opens the note, the evaluation or the team. Home asks once whether to allow them, and Settings has a switch for each kind. Private and coach-only notes never notify. They come through Firebase Cloud Messaging (Google), only after you allow them, and only on the official server: a self-hosted server needs its own Firebase project and app build (SELFHOSTING.md, section 9). The server sends none until it has a Firebase key.

## 0.17.2 (2026-11-01)

- **Password reset link** (#19): the reset mail can carry a link, `https://fletchr.de/reset/<code>`. On the phone it opens the app on the reset screen with the code filled in; without the app the page shows the code. The address the code was sent to is kept on the phone for the hour the code works, and asked for when it is missing. The mail has the link only when the server knows its website (`DJANGO_SITE_URL`, SELFHOSTING.md, section 7).

- **Links in invite texts** (#56): the share text of an invite or claim code contains `https://fletchr.de/join/<code>` on the official server, and the link opens the app (the signing and upload certificates are in `assetlinks.json`). A link tapped twice works the second time too.

## 0.17.1 (2026-11-01)

- **Home reloads after a connection loss** (#132): an error on Home goes away by itself when the connection returns or the app comes back to the front. A token refresh that hangs while the connection switches now ends after 10 seconds instead of blocking every request.

- **Camps in the schedule** (#133): a multi-day camp says "from <time>" on its first day, "all day" in between and "to <time>" on its last day.

- **New one-off in month view** (#137): the form starts on the day you picked.

- **Fixes**: a coach's session that was merged on the server disappears from the coach's list (#131); the Training list no longer keeps the previous account's sessions after sign-out (#134); "move to session" for a photo works (#135).

## 0.17.0 (2026-10-31)

- **Trainings in the phone's calendar, Android** (#107): Settings has a switch that writes the trainings, competitions and camps of your teams into a calendar of its own on the phone ("Fletchr", on this phone only). Every training is an entry of its own, so a cancelled or moved one simply disappears. Optional reminder. Turning it off or signing out removes the calendar. Needs the calendar permission, asked when you turn it on.

- **First start opens Home** (#130): a fresh install, or one whose sign-in expired, no longer flashes the sign-in screen and lands on Home in local mode.

## 0.16.0 (2026-10-31)

- **Month view in the schedule** (#106): the team's schedule has a "List | Month" toggle. The month shows the days with dots for what is on (cancelled ones hollow); a tap on a day lists its trainings below, with the same actions as the list. A camp over several days is on every day it covers and says "until <date>". The week starts on Monday in German and on Sunday in English (from the app language). No iCal feed (the device calendar is #107).

## 0.15.0 (2026-10-31)

- **Android backup leaves out photo and video files** (#93): the log, equipment and notes stay in Android's backup, the photo and video files do not (they would fill the backup limit).

- **Edit a note without an account** (#93): in local mode a note's text can be changed ("Change note" under the note, on the session and on a photo or clip).

- **Signing in with data from local mode uploads it** (#93): when you sign in or register and the phone holds sessions, equipment, notes, photos or videos from using the app without an account, one question appears: the counts, the account's email, "Share your existing sessions with your coaches?" (Yes / No, keep private, no preselection; Upload stays off until you answer) and Upload / Keep on this phone only / Cancel. Upload merges the data into the account on the phone (nothing the account has is changed), checks that it was written, then removes the local copy; the normal upload then sends it, videos on Wi-Fi only (the sync banner shows how many wait for Wi-Fi). Your answer sets who sees the uploaded sessions and the photos and videos that are in no session. For a registration the question comes before anything is sent, so Cancel creates no account. If moving the data fails, nothing is changed on the phone and you are not signed in. Nothing is asked when the phone holds nothing. Sign-out now always asks and says the screens will be empty and the data comes back at the next sign-in. Photos and videos have a new optional `visibility` in the upload (no server change).

- **Keep a session from your coaches** (groundwork for #80 and #77): every session has a `visibility`, `me` or `coaches`. On the session notes screen "Coaches can see this session" turns it on or off, and a lock marks private sessions in the lists. Settings has "New sessions are seen by" (needs a connection); photos and videos that are in no session follow it too (all that already exist, unless a clip has its own value). Existing sessions stay visible to coaches, and `coaches` is the default for every account. A coach no longer gets a private session anywhere: not in the lists, the live view, statistics, heatmap, arrow statistics, the team overview and ranking, the event pages, photos and videos (file and thumbnail), or notes (a note a coach wrote on a session that becomes private is hidden from them too, and returns when you share again). A coach cannot put a clip or a note into a private session. A session a coach opens for you starts at `coaches`; you can narrow it. Scale `me` < `coaches` < `team` < `everyone` is in `server/core/audience.py`, only the first two are accepted now ([ADR 0009](specs/adrs/0009-ordered-audience-scale.md)). New: `visibility` on sessions and in `/api/me/` (`profile.training_visibility`), and on photos and videos for a clip in no session. Migrations: `core/0010`, `training/0004`, `media/0004`. An old app does not send it and gets the default; a server older than this ignores it, and the app shows no lock then.

- **Photos and videos you uploaded stay on the phone** (#83, #84): after the upload the phone keeps the file, up to a limit you set in Settings ("Keep uploaded photos and videos": do not keep, 250 MB, 1 GB, 4 GB, no limit; 1 GB by default). The oldest unused go first. Kept clips play frame by frame and take notes and drawings without a connection; kept photos open full size. Settings shows what is kept and clears it. Only what you uploaded from this phone is kept, nothing is downloaded in the background, and what waits to upload is never removed.

- **Use the app without an account** (#93): the app opens on Home without an account, no sign-in needed. Sessions, equipment, notes (also with drawings on photos), photos and videos, statistics and the heatmap all work on the phone, and the app sends nothing to a server. Teams, coaches and evaluations need an account. Settings has "Backup: export and import" (one JSON file with sessions, equipment and notes; photo and video files are not in it) and "Sign in or register": signing in later keeps the data on the phone but does not upload it (uploading is planned). Signing out and deleting the account return to this mode, on Home, and the sign-in screen no longer has "Use without an account" (it is reached from Settings). Anyone who chose it earlier keeps their data. Statistics are computed on the phone and are tested against the server's with a shared file (`shared/stats-vectors.json`); the scoring vectors now cover every ring of every target face.

- **A clip that has not been uploaded yet can be played** (#83, #84): tapping it in the media screen opens the player on the file on the phone, frame by frame like any clip. Delete and move to a session work too. You can write notes and make drawings on your own photos and clips that wait to upload; they go up after the photo or clip. For an archer you coach this needs the upload first.

- **Your notes can be read without a connection** (#84): the phone keeps the notes about you (your own and those coaches shared with you) and, for coaches, the notes you wrote. The notes on a session, under a photo in the media screen and "from your coaches" on Home show them when there is no connection (with a line that says so). Changing and deleting a note still needs a connection. Needs a server with 0.14.0.

## 0.14.0 (2026-10-30)

- **Your photos and videos are listed without a connection** (#84): the phone keeps the list of your photos and videos and their small pictures, and the media screen shows them when there is no connection (with a line that says so). Full photos and videos still need a connection. Deleted ones disappear from the phone at the next sync. The small pictures use some storage (tens of MB for a thousand photos).

- **Server: what a phone needs to pull photos, videos and notes** (#84). Photos and videos have `updated_at` and the list takes `updated_after`; so does the list of notes. Deleted photos, videos and notes are listed at `GET /api/gone/` (only the id and the time are kept), for the people who may keep a copy. The app does not use this yet. Migrations: `core/0009_tombstone`, `media/0003_updated_at`.

- **Team schedule and trainings** (#104): a team gets weekly trainings (slots, edited in the team settings by coaches) and one-offs (competition, camp, extra training) in an agenda. A session, a note or a photo can be linked to the training that takes place then: the app suggests it, you confirm or pick "None", nothing is linked by time alone. A coach can write notes and add photos for archers at a training without opening a session for each. A session linked to a training shows that archer's notes and photos of it. Archers without a linked session (or a profile without an account) see the training as a row in the history, which opens the training with its notes and photos, and "Put into a session" moves them into a session. Notes can be about an earlier time. New endpoints: `/api/slots/`, `/api/events/` (agenda, mine, archers, attach). Three migrations (`training/0003`, `notes/0008`, `media/0002`); the server image needs `tzdata` (added as a dependency). Old apps show the training rows on a linked session but cannot choose trainings. Offline use of the schedule is not built yet.

- **Sessions come to the phone from the server** (#84): the phone now takes all your sessions with their ends and volume, not only those a coach opened. A new phone, or one after a reinstall, shows your whole history and can edit it. Results you enter on one phone arrive on the other at the next sync; an end deleted on one phone disappears on the other. Anything on a phone that has not been uploaded yet is never overwritten (the queued change goes up and wins). The first sync on a phone with a long history needs one request per session and can take a while.

- **Notes about your own training in the app** (#84): on a session of yours, on your photos and clips you can write a private note for yourself (no team, nobody else reads it). They are saved on the phone first like other notes. The list on a session says "My notes" instead of "Coach notes". A session on your phone has a new "Notes" link for this.

## 0.13.0 (2026-10-30)

- **Notes can be written without a connection:** a note (also one with a drawing on a photo or a frame of a clip) is saved on the phone at once and uploaded when there is a connection, after the photo, clip or session it is about. Until then it shows in the list as "waiting to upload" and can be taken back; a note the server refuses shows in the upload banner. Changing or deleting a note that is already up still needs a connection (#84).
- **Server: notes about your own training** (#84). Every archer can write a note about their own sessions, ends, photos and videos; it has no team, is always private and nobody else can read it. The app gets screens for it later. New `PUT /api/notes/<uid>/` creates a note by an id the app made, for notes written offline. Needs a migration (the team of a note becomes optional).
- **A bow that was used in a session stays in the list when you delete it:** the server refuses the delete, so the bow comes back at once and the upload banner says why ("deactivate it instead"). Before, it vanished from the list until you tapped "Give up" (#84).

## 0.12.0 (2026-10-29)

- **Equipment works without a connection:** bows and arrow sets are kept on the phone. You can add, change and delete them offline, and use new ones in a session straight away; they go up when there is a connection, before the sessions that use them. The list and the forms open from the copy on the phone, and the history shows the server's list when it can be reached. A change the server refuses (say, deleting a bow that was used in a session) shows in the upload banner, with "Give up" bringing the item back as the server has it. Needs a server with #98 (#84).

- **Sign-out asks first when something has not been uploaded:** the dialog says how many items are still on the phone; they stay there under your account and go up when you sign in again (#84).
- **Deleting your account also removes the photos and videos still waiting to upload,** and their files on the phone. Before, they stayed behind (#84).
- **Training log and upload queue are stored in files:** on Android the log and the queue of photos and videos were kept in the same SharedPreferences file as the settings, which was rewritten on every save. They now have one file each in the app's data folder. What is already on the phone moves over when the app first reads it; the old copy is removed only after the file was read back (#84).
- **Results are no longer lost when a session was deleted elsewhere:** if the server has deleted a session (for example on another phone) while ends or volume of it were still waiting to upload, the app keeps it and asks: "Keep as a new session" uploads it again under a new id, "Discard these results" drops it. Before, it was dropped without a word (#84).

## 0.11.0 (2026-10-29)

- **Training in the past:** a session can be started with a date and time (not in the future, at most 31 days back). A start in the past asks for a duration and creates a finished session, so a coach can add yesterday's training and attach photos and notes. "Reopen" is hidden for sessions that started more than 4 hours ago. The server refuses an end before the start (#89).
- **Move photos and videos between sessions:** in the photo view and the player ("Move to session", "Remove from session"), or several at once with "Select" in the grid. The archer's page can list what is "Not in a session", and a session screen offers the photos and videos taken around its time. The notes on a clip move with it. Media still waiting to upload can be moved too, also while it uploads. The delete confirmation of a session says that its photos and videos stay (#91).

## 0.10.1 (2026-10-29)

- **Server logging:** the `core`, `privacy` and `training` loggers now write INFO lines to the console (`docker compose logs django`). Before, the "Social sign-in refused" line with the Google `sub` (needed to attach a Google identity in the admin) was dropped.

## 0.10.0 (2026-10-28)

- **Sign in with Google (#78), Android, official server only:** a "Sign in with Google" button on the sign-in screen and "Register with Google" on the register screen (an invite or claim code is still needed to register). Google and email sign-in are separate accounts, nothing is matched by email or linked (ADR 0005). A Google account has no password: no password or email change in Settings, and export and deletion ask for a Google confirmation instead of the password. An admin can attach a Google identity to an account in the User admin. The button shows only with `VITE_GOOGLE_WEB_CLIENT_ID` set and the default server; the server needs `DJANGO_GOOGLE_CLIENT_IDS` (unset: endpoint answers 404). Needs the Google Cloud setup in `specs/design/accounts.md`.
- **Account transfer (admin):** `transfer_account <from> <to> --dry-run` and an action in the User admin move the data of one account to a new one (sessions, equipment, media, notes, evaluations, memberships, profile with picture). A test fails when a new model pointing at a user is not handled.
- Server: new endpoint `POST /api/auth/google/`; `has_password` and `sign_in_providers` on `/api/me/`; `sign_in` in the data export; migration `core/0008_socialidentity`; new dependencies `google-auth` and `requests`; new Capacitor plugin `@capgo/capacitor-social-login` (rebuild the APK). Texts about Google sign-in in the privacy pages need the legal review (#63).
- **Coach opens a session for an archer (#82):** on the archer's page a coach can open a session without results to attach photos, videos and notes. The archer finds it in the training list (shown as "Session") and chooses the type when adding results. If the archer starts their own session for the same training, the server merges the two (the archer's wins); media and notes move over and the phone follows. The session type may now be empty on the server, `GET /api/sessions/gone/` lists merged and deleted ids, and a `PUT` to a deleted session answers 410. One migration (`training/0002`). Old apps show a raw key for the empty type until updated.
- **Notes on photos:** a coach can write a note on a photo and draw on it (lines, angles, circles), as on a video frame. The photo opens in the player; the swipe view and the notes lists show the drawing. On the session and archer pages the frame link and the drawing buttons of a note now work (they did nothing before).
- **Deleting a photo or clip deletes its notes and drawings** (before, the notes of a clip stayed). Migration `notes.0005`.
- **Profile picture (#79):** optional, set on the profile screen (take a photo or choose one) and shown in the members list. Seen by you, the coaches and admins of your teams, and the archers of those teams for their coaches and admins. A coach can set the picture of a profile without an account. For an archer under 18 it waits for the parents' consent, like video. It is part of the data download and is deleted with "Delete my data" and the account.
- Server: new endpoints `/api/me/avatar/`, `/api/users/<id>/avatar/` and `/api/teams/<id>/archers/<id>/avatar/`; `avatar_url` on members, the archer and the profile; migration `core/0007_profile_avatar`; new dependency Pillow.

## 0.9.2, 2026-10-26

- **Placing arrows:** while the finger is down, the whole view zooms in around the spot, and a cross a bit above the finger marks it, so the finger no longer covers it. The spot is the one the unzoomed view would mark. No server changes, no migrations.

## 0.9.1, 2026-10-25

- **Fix:** a session you deleted on the phone showed up in the Training list, on Home and on an archer's page until the list refreshed (up to 15 s). It is hidden at once now. No server changes, no migrations.

## 0.9.0, 2026-10-25

Deeper statistics (milestone 3 is done).

- **Score by your rating:** per face and distance, the average score of the sessions you rated 1 to 5 for physical and for mental form.
- **Compare setups:** two equipment setups side by side (average, spread, group centre), for example before and after a limb change.
- **Numbered arrows:** a list of the numbered arrows that land farthest from the group of their session, for archers who number their arrows.
- Server: new endpoint `/api/stats/arrows/`; `physical_rating`, `mental_rating` and `setup` on the session points of `/api/stats/`. No migrations.

## 0.8.0, 2026-10-25

- **Statistics:** under each average chart the arrows per ring as bars; a heatmap screen ("Where the arrows land", by face, distance and period); a group chart with spread and the centre left/right and low/high over time; in the session view a line "Move the sight ..." (6 arrows or more, centre at least 0.5 cm off).
- **Centred score:** the session view shows the score of the plotted arrows next to what it would be with the centre of the group in the middle, and the average chart has a dashed second line. From 6 plotted arrows. Not an official score.
- **Team:** archers with no arrows in the last 7 days are marked, and a chip shows only them. A "Compare archers" screen (arrows and average per archer) that coaches see only when an admin switches it on in the team settings; it is off by default.
- Server: new endpoints `/api/stats/positions/` and `/api/teams/<id>/ranking/`, `show_ranking` on the team (migration `core.0006`).

## 0.7.0, 2026-10-24

- **Evaluations over time (finishes #46):** on the Progress screen "Up the most" and "Rated lowest" lists, and a radar chart by group (the latest coach evaluation against the first). Coaches and admins have a "Team ratings" screen on the team page: for each criterion the mean of every archer's newest coach evaluation. No server changes, no migrations.
- Website: link to the source code.

## 0.6.3, 2026-10-24

- **Deploy:** CI builds the server image and pushes it to `ghcr.io/fletchr-app/fletchr-server:<tag>`; `deploy/update.sh` pulls it instead of building on the server, and builds there only when the image cannot be pulled. No app changes, no migrations.

## 0.6.2, 2026-10-24

- **Progress of evaluations:** the goals of the newest evaluation show on Home, and a Progress screen (from the evaluation list) has a chart per group of the form with the coach's ratings and the archer's own, and the change per criterion. The radar chart, the improvement lists and the team averages are still to come. No server changes, no migrations.
- First release deployed from CI.

## 0.6.1, 2026-10-24

- **Deploy from CI:** `deploy/update.sh` could not take its lock as the deploy user and could be changed under itself when the checkout moved to the new tag. Both fixed. No migrations, no app changes.

## 0.6.0, 2026-10-24

Evaluations, notes on frames, and deploying from CI. This also covers 0.4.0 and 0.5.0, which were not written up here.

- **Evaluations:** forms per team with versions (a default shooting-technique form with 20 criteria, own wording), a rating from 1 to 5 per criterion with a comment and an optional frame of a video, a date, goals, and self-assessments by archers. A coach's evaluation is visible to coaches only until the coach shares it, and can take it back. "New evaluation" on the archer's page.
- **Frame notes and drawings:** a note can be attached to a frame of a video; lines, arrows and angles can be drawn on a frame.
- **Videos of under-18s:** need a consent recorded by a coach or admin (the mechanism only).
- **Your data:** the export lists photos and videos and offers a zip download; deleting data removes them too. Privacy texts updated (photos, videos, evaluations, backups up to about 12 months).
- **Gallery:** all photos and videos by day, with a full-screen swipeable photo viewer.
- **Versions:** `/api/health/` returns `min_app_version`; the app warns when it is too old or the server is behind.
- **Backups:** `deploy/backup.sh` with an optional restic copy off the server.
- **Deploy:** pushing a release tag can update the server (`deploy/update.sh`, backup first, health check, rollback); `SELFHOSTING.md` replaces the old deployment guide.

Update the server with `deploy/update.sh v0.6.0`, or `git pull` on `main` and `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build`: **new migrations** (`media`, `core` 0005, `notes` 0003 and 0004, `evaluations`). No new required settings.

## 0.3.0, 2026-10-24

Photos and videos.

- **Add photo or video:** one button opens a sheet (take a photo, record a video, choose from the gallery), on a session and on an archer's page. Everyone adds to their own sessions; coaches add to the sessions and the profile of the archers they coach. The uploader or the archer can delete a photo or video, other coaches cannot.
- **Done on the phone:** a photo is shrunk to 2048 px and loses what the camera wrote into it (the position among it); a video is converted by a native plugin (720p on the short side, no audio, every frame, slow motion on its real timeline at the capture rate, a keyframe every 10 frames, no GPS). A clip over 60 seconds of real time is refused. The tile shows the picture or the first frame with a spinner or the progress, and can be cancelled; a failure stays with its message.
- **Offline:** what is added waits on the phone and goes up by itself, oldest first. Videos wait for Wi-Fi unless Settings, App, "Upload videos" says any connection.
- **Server:** the `media` app with `/api/media/` (files served only through permission checks, signed links for the player, Range requests), limits of 60 s and 50 MB per video, 5 MB per photo and 2 GB per archer.
- **Not yet:** the gallery of all media (#40), the frame-by-frame player (#41), the export and deletion of media under "Your data" (#47): until then "Delete my data" leaves photos and videos on the server (deleting the account removes them). Videos were tested with synthetic clips and one phone; battery, heat and other phones are untested.

Update the server with `git pull` on `main` and `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build`: **one new migration** (`media`), new optional setting `DJANGO_MEDIA_QUOTA_MB` (2048). The web server must allow request bodies of about 60 MB (plain nginx: `deploy/nginx/02-fletchr-https.conf` has it; with a panel such as Plesk, check the limit of the site: `SELFHOSTING.md`). The privacy pages and the website are unchanged.

## 0.2.0, 2026-10-23

The gaps of the first version are closed.

- **Home:** this week's arrows and the last session, and a start button for someone who has not trained yet.
- **Session notes:** weather (chips and details), physical and mental form (1 to 5), goals and notes, entered on the session screen at any time, shown to coaches, part of the export.
- **Numbered arrows:** an optional number row while entering an end, with the next number suggested across ends; the numbers show in the end list and on the session plot.
- **Profile:** dominant hand and eye, date of birth (optional) and units (metric or imperial). Coaches see hand, eye and the age, not the date of birth; for a profile without an account the coach can fill the fields in.
- **Units:** distances in yards and group sizes in inches for imperial.
- **Settings:** Profile and Sign-in are separate screens; units, theme and language are choices in the App list.
- **Server:** profile validation, `arrow_number` limits (1 to 99), the coach's profile fields; no database migrations and no new environment settings.

Update the server with `git pull` on `main` and `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build`; the website with `deploy/site.sh` (the privacy pages changed).

## 0.1.0, 2026-10-23

First tagged version: accounts, teams and invites, equipment, offline session logging with arrows on the target face, statistics, coach notes, export and deletion of data, German and English, forgotten password by email, the website with the legal pages, the About page with the app and server version.
