# App Store: listing, forms, screenshots

Status: draft, nothing entered in App Store Connect yet
Date: 2026-12-04

Part of stage 3 of [2026-12-04-ios-build.md](2026-12-04-ios-build.md). The Google side is [specs/steering/play-listing.md](../steering/play-listing.md); the privacy answers are the same data, only Apple's categories differ. Everything marked **[check]** is from memory of App Store Connect and Apple's guidelines, not read in the Console today. Verify it there before submitting.

## Decisions (2026-12-04, with Tim)

- **iPhone only.** `TARGETED_DEVICE_FAMILY = "1,2"` becomes `1` in both configurations of `ios/App/App.xcodeproj/project.pbxproj`. No iPad screenshots, no iPad layout to check. Needs a new build (patch tag) before the first review submission.
- **Screenshots from the CI simulator**, no Mac. A separate workflow runs the app on a 6.9 inch simulator, signed in to the review demo account on production, and takes one picture per screen (decided 2026-12-05, replaces the earlier idea of a test server with `seed_demo`). Dark theme, like the Play screenshots.
- **Demo account for Apple's review: a fixed account on production** (`app.fletchr.de`), e-mail and password, in the review notes only (not in this repo).
- **Registration as on Android** (decided 2026-12-04): by invite code, local mode without one. No way for coaches to start a team in the app for the store release. The review notes say so (stage 4).
- **Copyright line**: `2026 Tim-Oliver Husser` (year and owner, no "@", no "©"; Apple's field gives an example **[check]**). The owner must match the name of the developer account.
- **EU trader status (DSA)**: Tim decides in App Store Connect whether he acts as a trader or not (a free open-source app without income points to non-trader, which keeps the address off the product page; a legal question, not settled here).
- **Texts in German and English**, drafted below from the Play listing, for Tim to read through.

## Stage 0: external TestFlight (archers as testers)

Internal testing is limited to people with a role in the App Store Connect team (up to 100), so the archers go through **external testing** **[check the limits and the wording in the Console]**:

- [ ] A group under TestFlight, "External testing" (for example "Archers"). Testers join by e-mail invitation, or by a **public link** (up to 10,000 testers, no e-mail needed; the link can be switched off; anyone with it can join, so send it only to the archers).
- [ ] "Test Information" for the app: description of what to test, feedback e-mail (kontakt@fletchr.de), contact data, and the **review notes with a demo account** (the same text as stage 4: local mode without an account, invite-only registration, Sign in with Apple, account deletion path). Apple's Beta App Review checks the **first build** of each version before external testers get it (usually about a day **[check]**); later builds of the same version often pass without a full review.
- [ ] A short note to the archers: install the TestFlight app from the App Store, open the link, install Fletchr; to register they need an **invite code** from their team (same as on Android); how to send feedback (TestFlight's screenshot feedback, or e-mail).
- [ ] Tester limits to tell them: a TestFlight build expires after 90 days **[check]**, so a new build must go out before; each new build asks them to update.
- [ ] Feedback goes into issues, fixes as patch tags like 0.37.2 (the pipeline uploads every tag to TestFlight).

## Stage 1: what has to change in the app before review

- [ ] iPhone only (above).
- [ ] The iOS listing must not promise what iOS lacks: no video recording or conversion (`canRecordVideo` is Android only), no Google sign-in (stage C of the Apple plan). The texts below leave both out. Playing a clip uploaded by a coach probably works **[check on the phone]**.
- [ ] `PrivacyInfo.xcprivacy` (privacy manifest). Apple wants one for apps that use "required reason" APIs (file timestamps, user defaults, disk space, system boot time) and for the SDKs' own data **[check]**. The app and Capacitor plugins use `UserDefaults` (Preferences) at least. Without it, App Store Connect mails a warning after the upload, so wait for that mail before writing it: it names the missing API categories.
- [ ] Account deletion in the app (Guideline 5.1.1(v)): exists (Settings, Your data, "Delete my account"), with the Apple token revoke. Name the path in the review notes.
- [ ] Sign in with Apple visible on the first sign-in screen (Guideline 4.8): done. The button's look is only roughly to Apple's rules **[check the Human Interface Guidelines]**; a rejection over the button is cheap to fix.
- [ ] Registration is invite-only. Apple's reviewers may reject an app that "requires" an account for everything (Guideline 5.1.1(v), 4.2). Local mode works without one, which is the argument; say so in the review notes, with the invite code or demo account **[check]**.

## Stage 2: screenshots in CI

Apple requires the 6.9 inch iPhone set (1320 x 2868 px, or 1290 x 2796) and scales it down for smaller phones; 6.5 inch only if no 6.9 inch is given **[check the current size table]**. Up to 10 per language; the first three show in search results, so the order matters.

Decided 2026-12-05 (with Tim): the app signs in to the **review demo account on production** (`app.fletchr.de`, admin with coach rights in the "Play Review Team"), no test server, no `seed_demo`. Dark theme. German and English. The **Play screenshots** are made again in the same run, by a second job on an Android emulator with the same flows, so both stores show the same data from the same day.

### Data (added on production by Claude, 2026-12-05)

The demo account had 12 sessions with 247 arrows (2026-10-04 to 12-02), 2 setups, a second archer with 5 sessions, 3 notes and 1 evaluation with one rating. Added with Django shell scripts (fixed ids, each with a script that removes exactly what it added; the scripts are not in the repo):

- [x] Names: account "Anna Trainer", team "BS Musterstadt" (were "Play Reviewer" and "Play Review Team"; the login is unchanged).
- [x] A rendered **photo** and a rendered 4 s **clip** of a target (no people), both of the second archer, each with a coach note and a drawing; the clip's note is on its last frame.
- [x] **Schedule**: three weekly slots (Tue, Thu 18:00 to 20:00, Sat 10:00 to 12:00) from 2026-12-07 (the schedule list shows four weeks back, so an earlier start fills the top with past dates), and a competition on 2027-01-16.
- [x] **Sessions**: 8 scoring sessions of the coach (2026-11-03 to 12-03, 30 or 60 arrows) and 4 of the archer, and a full evaluation of the archer (all 20 criteria of the team's template).
- [ ] Run the workflow soon: statistics and schedule depend on today's date, so the pictures get emptier as the data ages.

### Workflow `store-screenshots.yml`, job `ios`

- [ ] `workflow_dispatch` only, never on push or pull request (the repository is public, the jobs get a secret).
- [ ] Two secrets, set by Tim: `DEMO_EMAIL`, `DEMO_PASSWORD`. Claude never sees the values.
- [ ] Build as in `ios-build.yml` (unsigned, simulator SDK), but with `VITE_SERVER_URL=https://app.fletchr.de` as in `release-ios.yml`.
- [ ] Simulator: "iPhone 17 Pro Max" or the largest Pro Max the image has; fail if the screenshot is not 1320 x 2868 **[check the device list on the runner image]**. Dark appearance with `xcrun simctl ui <udid> appearance dark` (the app's theme defaults to "system"). Clean status bar with `xcrun simctl status_bar <udid> override --time 9:41 --batteryState charged --batteryLevel 100 --cellularBars 4 --wifiBars 3`.
- [ ] Language: one pass per language, simulator language via `defaults write -g AppleLanguages` and `AppleLocale`, then reinstall or relaunch The app follows the device language when nothing is saved (seen on the emulator); the flow also picks it in the app's settings..
- [ ] Driving: **Maestro** (YAML flows, no Xcode project edits). Flows in `e2e/screenshots/` (`sign-in.yaml`, `store.yaml`), driven by `ios.sh` and `android.sh`: taps by text, every label as `English|German`. Tested on an Android emulator against production, both languages **[not yet run on iOS: how Ionic elements show up in Maestro's view hierarchy there, and Maestro's iOS driver build on first start]**.
- [ ] Notification permission: launch with notifications denied (`launchApp: permissions`), so no dialog covers a screen and the simulator registers no push token on the demo account.
- [ ] **Read only on production**: the flows open screens and never tap save, upload or delete. Sign-in creates a token, nothing else.
- [ ] **Password hygiene**: GitHub masks the secret in the log, but Maestro's own output folder (`~/.maestro/tests`) records the typed text. Upload only the PNGs, never Maestro's debug output.
- [ ] Output: artifact `ios-screenshots` with `de/NN-name.png` and `en/NN-name.png`. Tim uploads them to App Store Connect by hand (`fastlane deliver` later, if ever). Artifacts of a public repository are visible to others **[check]**; only demo data is in them.
- [ ] The sign-in flow later doubles as the simulator smoke test.

### Job `android` (Play screenshots)

- [ ] Same workflow, same secrets, same flows in `e2e/screenshots/`. Linux runner with KVM, emulator via `reactivecircus/android-emulator-runner`, a recent API level with Google APIs (not Play Store, so `adb root` works).
- [ ] Build: `VITE_SERVER_URL=https://app.fletchr.de`, `npx cap sync android` with the default https scheme (not `CAP_ANDROID_SCHEME=http`: production's CORS list has `https://localhost`, which works), `./gradlew assembleDebug`. The debug build is `de.fletchr.app.dev` named "Fletchr Dev"; the name shows only in the launcher, not on the screens.
- [ ] Size: Play wants the longer side at most twice the shorter **[check the limits in the Play Console]**, modern phones are about 20:9. Either an emulator profile at 1080 x 2160, or crop the status and navigation bars away as for the current Play screenshots (1200 x 2324). Prefer the profile; crop only if the layout looks wrong at 2:1.
- [ ] Dark with `adb shell cmd uimode night yes`; clean status bar with the System UI demo mode (`sysui_demo_allowed`, clock 09:41, full battery), or cropped away.
- [ ] Language: the device locale via `adb root` and `setprop persist.sys.locale` (it decides the date formats), and the app's own setting in the flow. One pass per language.
- [ ] Notifications denied at launch, as on iOS (Android 13 and later ask).
- [ ] Output: artifact `android-screenshots` with `de/` and `en/`. Tim uploads them in the Play Console by hand and replaces `resources/play-screenshots/` in the repo (commit after his yes).

### Screens (order = order in the store)

1. A session with the group plot (the motif of the first Play screenshot).
2. Statistics.
3. The team schedule.
4. A video with a frame note.
5. An archer page from the coach's side.
6. An evaluation.
7. Heatmap.
8. Equipment.
9. Training list.

Placing an arrow on the face (live entry) is left out: it would need a new session, which writes to production. Play takes at most 8 phone screenshots (see `specs/steering/play-listing.md`), so the training list (9) is left out there.

## Stage 3: texts

Limits **[check]**: name 30, subtitle 30, promotional text 170, description 4000, keywords 100 (comma-separated, no spaces, no words already in name or subtitle), "What's new" 4000. Counts below were measured.

Fields not tied to a language: primary category **Sports** (secondary: Health & Fitness, optional), support URL https://fletchr.de, marketing URL https://fletchr.de, privacy policy URL https://fletchr.de/en/privacy/ (German: https://fletchr.de/datenschutz/), copyright "2026 Tim-Oliver Husser", version text from `CHANGELOG.md`.

### English (U.S.)

**Name** (25): `Fletchr: Archery training`

**Subtitle** (24): `Archery log and coaching`

**Promotional text** (157):

```
Plot every arrow, see where your groups land and keep your equipment in one place. Works on your phone alone; join a team when you want to work with a coach.
```

**Keywords** (98):

```
bow,arrow,target,recurve,compound,barebow,coach,score,sight,heatmap,club,field,indoor,groups,diary
```

**Description**:

```
Fletchr is a training log for archers and a coaching tool for their coaches. Plot every arrow, see where your groups land, keep your equipment in one place, and work with your coach on photos and notes.

LOG YOUR TRAINING
• Sessions with ends and arrows: place each arrow on the target face (the view zooms in under your finger) or type in the score
• Scoring, competition, volume and technique sessions, indoor or outdoor, any distance, 1 to 12 arrows per end
• World Archery faces: 122, 80, 60 and 40 cm, compound small 10, 6-ring, triple faces (vertical and triangle), field faces, and a blank face
• Number your arrows to find the one that flies differently
• Weather, physical and mental form, notes for yourself
• Add a session afterwards, up to 31 days back
• Enter arrows without a connection

SEE YOUR PROGRESS
• Arrows per week, average score per session, arrows per ring
• Group size and centre, with a hint which way to move the sight
• Heatmap: where your arrows land over 30 days, 90 days, a year or all time
• Compare two setups, see how your form ratings relate to your score
• Per-arrow statistics for numbered arrows

EQUIPMENT
• Bows (recurve, compound, barebow, longbow, traditional) with riser, limbs, draw weight, brace height, tiller, plunger, sight and more
• Arrow sets with shaft, spine, length, point weight, nocks and fletching
• Every change is kept as a revision, so you know what you shot with

NO ACCOUNT NEEDED
Fletchr works on your phone alone. Sessions, equipment, notes, photos and statistics stay on the phone and nothing is sent anywhere. Back up with an export file. If you join a team later, you choose whether to upload what you logged and who may see it.

FOR COACHES AND TEAMS
• Teams with archers, coaches and admins; people join with an invite code or link
• Coach notes about an archer, a session or a single end, with three levels: only me, coaches of the team, or shared with the archer
• Photos on sessions and archers, shrunk and stripped of their metadata
• Evaluations with your team's own forms: a rating per criterion, comments and goals. You decide when the archer sees it. Archers can rate themselves too
• Profiles for archers without an account: keep notes and sessions for them; they take the profile over later with a code
• Open a session for an archer to attach photos and notes; it merges with the archer's own
• Team schedule with weekly trainings, competitions and camps
• An optional ranking of the archers, off by default

YOUR DATA, YOUR CHOICE
• No ads, no analytics, no tracking
• Keep a session private from your coaches
• Download all your data, delete your data or your whole account in the app
• Server in the EU
• Sign in with email or Sign in with Apple
• English and German

Accounts are by invitation: you register with a code from your team. Without one, use the app on your phone alone.

Fletchr is open source (AGPL) and you can run your own server.
```

**What's new** (first version): `First version for iPhone.`

### Deutsch

**Name** (28): `Fletchr: Bogensport-Training`

**Untertitel** (26): `Trainingsbuch und Coaching`

**Werbetext** (159):

```
Trag jeden Pfeil ein, sieh, wo deine Gruppen liegen, und behalte deine Ausrüstung im Blick. Funktioniert allein auf dem Handy, im Team auch mit deinem Trainer.
```

**Schlüsselwörter** (100):

```
Bogen,Pfeil,Scheibe,Recurve,Compound,Blankbogen,Trainer,Ringe,Visier,Heatmap,Verein,Feld,Halle,Passe
```

**Beschreibung**:

```
Fletchr ist ein Trainingstagebuch für Bogenschützen und ein Werkzeug für ihre Trainer. Trag jeden Pfeil ein, sieh, wo deine Gruppen liegen, behalte deine Ausrüstung im Blick und arbeite mit deinem Trainer an Fotos und Notizen.

TRAINING EINTRAGEN
• Trainings mit Passen und Pfeilen: jeden Pfeil auf der Auflage setzen (die Ansicht zoomt unter dem Finger) oder die Ringzahl eintippen
• Wertungs-, Wettkampf-, Umfang- und Techniktraining, Halle oder draußen, jede Entfernung, 1 bis 12 Pfeile je Passe
• World-Archery-Auflagen: 122, 80, 60 und 40 cm, Compound mit kleiner 10, 6-Ring, Dreifachauflagen (senkrecht und Dreieck), Feldauflagen und eine leere Auflage
• Pfeile nummerieren und den finden, der anders fliegt
• Wetter, körperliche und mentale Form, Notizen für dich selbst
• Training nachtragen, bis zu 31 Tage zurück
• Pfeile ohne Netz eintragen

FORTSCHRITT SEHEN
• Pfeile pro Woche, Durchschnitt je Training, Pfeile je Ring
• Gruppengröße und -mitte, mit Hinweis, wohin das Visier soll
• Heatmap: wo deine Pfeile landen, über 30 Tage, 90 Tage, ein Jahr oder alles
• Zwei Setups vergleichen, sehen, wie deine Formbewertung mit dem Ergebnis zusammenhängt
• Statistik je Pfeil für nummerierte Pfeile

AUSRÜSTUNG
• Bögen (Recurve, Compound, Blankbogen, Langbogen, traditionell) mit Mittelteil, Wurfarmen, Zuggewicht, Standhöhe, Tiller, Button, Visier und mehr
• Pfeilsätze mit Schaft, Spine, Länge, Spitzengewicht, Nocken und Befiederung
• Jede Änderung bleibt als Version erhalten, damit du weißt, womit du geschossen hast

OHNE KONTO
Fletchr funktioniert allein auf deinem Handy. Trainings, Ausrüstung, Notizen, Fotos und Statistik bleiben auf dem Handy, nichts wird verschickt. Sicherung per Exportdatei. Wenn du später einem Team beitrittst, entscheidest du, ob das Eingetragene hochgeladen wird und wer es sehen darf.

FÜR TRAINER UND TEAMS
• Teams mit Schützen, Trainern und Admins; Beitritt mit Einladungscode oder -link
• Trainernotizen zu einem Schützen, einem Training oder einer einzelnen Passe, in drei Stufen: nur für mich, Trainer des Teams oder mit dem Schützen geteilt
• Fotos an Trainings und Schützen, verkleinert und ohne Metadaten
• Bewertungen mit den eigenen Formularen des Teams: eine Bewertung je Kriterium, Kommentare und Ziele. Du entscheidest, wann der Schütze sie sieht. Schützen können sich auch selbst bewerten
• Profile für Schützen ohne Konto: Notizen und Trainings für sie führen; sie übernehmen das Profil später mit einem Code
• Ein Training für einen Schützen eröffnen, um Fotos und Notizen anzuhängen; es wird mit dem eigenen Training des Schützen zusammengeführt
• Trainingsplan des Teams mit wöchentlichen Trainings, Wettkämpfen und Lehrgängen
• Eine Rangliste der Schützen, wenn gewünscht, standardmäßig aus

DEINE DATEN, DEINE ENTSCHEIDUNG
• Keine Werbung, keine Analyse, kein Tracking
• Ein Training vor den Trainern privat halten
• Alle Daten herunterladen, deine Daten oder dein ganzes Konto in der App löschen
• Server in der EU
• Anmeldung mit E-Mail oder mit Apple
• Deutsch und Englisch

Konten gibt es auf Einladung: Du registrierst dich mit einem Code deines Teams. Ohne Code nutzt du die App allein auf dem Handy.

Fletchr ist Open Source (AGPL), und du kannst einen eigenen Server betreiben.
```

**Neu in dieser Version**: `Erste Version für iPhone.`

Notes on the texts:

- Videos are left out on purpose (recording and conversion do not exist on iOS yet). Add them back when the Swift plugin ships.
- "Server in the EU" as in the Play text; say Germany only after the data centre is confirmed.
- The name "Fletchr: Archery training" must be free in the App Store; the record "Fletchr" exists, a longer name is set on the version page **[check]**. Apple rejects keyword stuffing in the name; this one is short and matches the Play name.

## Stage 4: forms in App Store Connect

- **App Privacy ("nutrition labels")**: same data as the Play form, Apple's categories. Collected, linked to the user, not used for tracking: Contact info (name, e-mail), Identifiers (user ID), User content (photos, other user content: sessions, notes, evaluations), Health & Fitness (fitness: training data, form ratings; declare to be safe), Other data (date of birth, dominant hand and eye). Purpose for all: App functionality (e-mail, name, user ID also account management). No tracking, no third-party advertising, no analytics. Not collected: location, contacts, browsing history, diagnostics. "Sign in with Apple" adds nothing beyond the e-mail and name already counted. **[check each category's wording in the Console]**
- **Age rating** (questionnaire): none of violence, sexual content, profanity, drugs, gambling, horror. Archery with targets: answer the weapons question the way the Console words it; expected 4+ or 9+ **[check]**. "Unrestricted web access": No; user-generated content: yes within invite-only teams (the Console asks about moderation and reporting: Apple's Guideline 1.2 asks for a way to report and block content for apps with user content **[check; coach notes and photos are visible to the team only, which may count as private sharing and not UGC]**).
- **Content rights**: the app contains no third-party content.
- **Pricing and availability**: free, all countries, or limited to those the privacy text covers (decide).
- **Export compliance**: already set in `Info.plist` (`ITSAppUsesNonExemptEncryption` false), HTTPS only. France may still ask for documents if distributed there **[check]**.
- **EU trader status (Digital Services Act)**: required for distribution in the EU; Apple shows address and contact data on the product page **[check what the account already holds]**. Same question as for Play.
- **Review information**: contact (name, phone, e-mail), demo account (e-mail, password), notes:
  - Local mode works without any account.
  - Accounts are invite-only; the demo account is a coach in a team with an archer, a profile without an account, sessions and an evaluation.
  - Sign in with Apple is offered next to e-mail; account deletion is under Settings, Your data, "Delete my account".
  - Video recording is not offered on iOS.
- **Version "What's new"**, **screenshots** per language, **build** (the TestFlight build that passed the checklist).

## Order

Decision 2026-12-04: **stay in TestFlight for now**, Tim's archers test first. The store release comes after that, so the store listing below is prepared, not submitted.

1. Done: Tim's own run of the [checklist](2026-12-04-ios-build.md) on build 3 (0.37.2), except the hidden address.
2. **External TestFlight** (stage 0 below): archers install through TestFlight, feedback comes back, fixes go out as patch tags.
3. Stage 1 (anything the testers find), then stage 2 (screenshots in CI), in parallel with stage 4.
4. Stage 3 and 4 in App Store Connect, then "Submit for review". Review takes about a day, sometimes more **[check]**. Not before the archers have used the app for a while.

## Check before submitting

- Current size table for screenshots, the exact field limits, the names of the privacy categories.
- Whether Apple accepts an invite-only registration with local mode as the free path (Guideline 5.1.1, 4.2); decided to keep it as on Android, so the review notes carry the argument.
- Whether user content needs report and block functions (Guideline 1.2).
- `PrivacyInfo.xcprivacy`: what App Store Connect's mail after the upload asks for.
- Hosting location (Cologne and Strasbourg per the privacy page).
- The trader / non-trader answer (Tim).
- Maestro on the current macOS runner image.
