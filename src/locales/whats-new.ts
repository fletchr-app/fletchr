import type { WhatsNewEntry } from '@/lib/whats-new';

// What changed for the people using the app, per version, in English and German. Shown once after an update and under
// Settings, "What's new". Only app changes, no server or operator notes (those are in CHANGELOG.md). Short points,
// du in German. A release adds its entry here (specs/steering/releasing.md).
export const WHATS_NEW: WhatsNewEntry[] = [
  {
    version: '0.40.0',
    en: [
      'Coaches and admins always count as archers now: they show up in member lists, overview, ranking and agenda, and other coaches see their sessions and equipment. The switch in Settings is gone.',
      'A lost answer on a bad connection no longer signs you out of the app.',
    ],
    de: [
      'Coaches und Admins zählen jetzt immer als Schützen: Sie erscheinen in Mitgliederlisten, Übersicht, Rangliste und Agenda, und andere Coaches sehen ihre Trainings und Ausrüstung. Den Schalter in den Einstellungen gibt es nicht mehr.',
      'Eine verlorene Antwort bei schlechter Verbindung meldet dich nicht mehr aus der App ab.',
    ],
  },
  {
    version: '0.39.0',
    en: [
      'New accounts share trainings and equipment with team and friends. Under 18 it stays with your coaches. Change it any time in Settings.',
      'Your competition class (DSB or World Archery) is on your profile, from your date of birth and details. Coaches can set another one for the season.',
      'Settings, Sign-in: link email, Google and Apple to one account and sign in with any of them.',
    ],
    de: [
      'Neue Konten teilen Trainings und Ausrüstung mit Team und Freunden. Unter 18 bleibt es bei deinen Coaches. Ändern kannst du das jederzeit in den Einstellungen.',
      'Deine Wettkampfklasse (DSB oder World Archery) steht im Profil, aus Geburtsdatum und Wettkampfangaben. Coaches können für die Saison eine andere festlegen.',
      'Einstellungen, Anmeldung: E-Mail, Google und Apple mit einem Konto verknüpfen und dich mit jedem davon anmelden.',
    ],
  },
  {
    version: '0.38.0',
    en: [
      'iPhone: notifications from your coaches and team, with the same switches as on Android (Settings, Notifications).',
      'iPhone: record videos or choose them from the gallery. The frame-by-frame player works with them.',
      'iPhone: your trainings and events can go into a calendar of their own on the phone (Settings).',
    ],
    de: [
      'iPhone: Benachrichtigungen von deinen Coaches und deinem Team, mit denselben Schaltern wie auf Android (Einstellungen, Benachrichtigungen).',
      'iPhone: Videos aufnehmen oder aus der Galerie wählen. Der Einzelbild-Player funktioniert damit.',
      'iPhone: Deine Trainings und Termine können in einen eigenen Kalender auf dem Handy (Einstellungen).',
    ],
  },
  {
    version: '0.36.0',
    en: [
      'Homework: coaches give exercises, you tick them off on Start, without a connection too.',
      'For competitions: enter your associations, licence numbers and bow types under Settings, Account. Only you and your coaches see them.',
      "Clubs: choose your club from the list. Team admins set the team's club.",
      'New achievements and badges are celebrated fullscreen.',
      'For coaches at a computer: app.fletchr.de/web now has coach notes and homework too.',
    ],
    de: [
      'Hausaufgaben: Coaches geben Übungen auf, du hakst sie auf Start ab, auch ohne Verbindung.',
      'Für Wettkämpfe: Trag unter Einstellungen, Konto deine Verbände, Lizenznummern und Bogenarten ein. Das sehen nur du und deine Coaches.',
      'Vereine: Wähle deinen Verein aus der Liste. Team-Admins legen den Verein des Teams fest.',
      'Neue Erfolge und Abzeichen werden im Vollbild gefeiert.',
      'Für Coaches am Rechner: Unter app.fletchr.de/web gibt es jetzt auch Trainernotizen und Hausaufgaben.',
    ],
  },
  {
    version: '0.35.0',
    en: ['Coaches at a computer can now sign in to app.fletchr.de/web with Google too.'],
    de: ['Coaches am Rechner melden sich unter app.fletchr.de/web jetzt auch mit Google an.'],
  },
  {
    version: '0.34.0',
    en: [
      'Checklists: coaches build checklists for their team and assign them to archers. Ticking works without a connection too.',
      "Ready-made templates: a beginners' course in six lessons and the technique form, as a start for your own checklists and forms.",
      "A PDF on a checklist: your club's booklet or handout, opened on the phone, offline after the first time.",
      'Badges: coaches award their own badges. They show on the profile and next to the name, with a notification.',
      'Achievements: Fletchr awards achievements for sessions, arrows, the first gold, 10 and X, competitions and streaks.',
      'Team page for coaches: one team on one page, switch teams at the top.',
      'For coaches at a computer: app.fletchr.de/web has checklists, evaluations, badges, statistics, members and the schedule. Sign in with email and password.',
    ],
    de: [
      'Checklisten: Coaches bauen Checklisten für ihr Team und weisen sie Schützen zu. Abhaken geht auch ohne Verbindung.',
      'Fertige Vorlagen: ein Anfängerkurs in sechs Lektionen und der Technikbogen, als Start für eigene Checklisten und Bewertungsbögen.',
      'PDF an der Checkliste: ein Heft oder Handout des Vereins, auf dem Handy zu öffnen, nach dem ersten Mal auch offline.',
      'Abzeichen: Coaches vergeben eigene Abzeichen. Sie stehen auf dem Profil und neben dem Namen, mit Benachrichtigung.',
      'Erfolge: Fletchr vergibt Erfolge für Trainings, Pfeile, die erste Gold, 10 und X, Wettkämpfe und Serien.',
      'Team-Seite für Coaches: ein Team auf einer Seite, oben wechselst du das Team.',
      'Für Coaches am Rechner: Unter app.fletchr.de/web gibt es Checklisten, Bewertungen, Abzeichen, Statistik, Mitglieder und den Trainingsplan. Du meldest dich mit E-Mail und Passwort an.',
    ],
  },
  {
    version: '0.33.0',
    en: ['Read scores aloud: the phone says each arrow and, on confirm, the end and the total. Turn it on in Settings, Training.'],
    de: ['Ringe ansagen: Das Handy sagt jeden Pfeil an und beim Bestätigen die Passe und die Gesamtsumme. Einschalten unter Einstellungen, Training.'],
  },
  {
    version: '0.32.0',
    en: [
      'New on Start: a feed of your sessions and those of your team and friends.',
      'New tabs: Start, Statistics, Team, You, Settings. Tap a name to open the profile.',
      'Thumbs up and comments on sessions, with notifications.',
      'Friends: find archers by name and send a request.',
      'Who sees a session: now also My team, Team and friends, and Everyone.',
      'New setting "Equipment is seen by".',
      'Remove friends and block people, right on their profile.',
      'Others see a session only once it is finished. The app finishes sessions left open for 4 hours.',
    ],
    de: [
      'Neu auf Start: ein Feed mit deinen Trainings und denen von Team und Freunden.',
      'Neue Tabs: Start, Statistik, Team, Du, Einstellungen. Ein Tipp auf einen Namen öffnet das Profil.',
      'Daumen hoch und Kommentare unter Trainings, mit Benachrichtigungen.',
      'Freunde: Suche Bogenschützen nach Namen und schick eine Anfrage.',
      'Wer ein Training sieht: jetzt auch Mein Team, Team und Freunde, und Alle.',
      'Neue Einstellung „Ausrüstung sehen“.',
      'Freunde entfernen und Personen blockieren, direkt auf dem Profil.',
      'Andere sehen ein Training erst, wenn es beendet ist. Offene Trainings beendet die App nach 4 Stunden.',
    ],
  },
  {
    version: '0.31.0',
    en: [
      'Ends one after the other: confirming an end opens the next one straight away. The back arrow leads to the session.',
      'The arrow buttons at the bottom of the end screen step through the ends of the session. Changes to an end are saved with the check mark, Undo takes them back.',
      'The session page shows the plots and the list of ends; tap an end to change it. Finish and New end are at the bottom.',
      'Finishing a session asks first, and you stay on the session afterwards.',
      'On tall faces (3 spots on top of each other) you can start placing an arrow beside the face.',
      'This list of changes appears after an update, and under Settings, "What\'s new".',
    ],
    de: [
      'Passen nacheinander: Nach dem Bestätigen öffnet sich gleich die nächste Passe. Der Pfeil oben links führt zum Training.',
      'Mit den Pfeiltasten unten auf dem Passen-Bildschirm blätterst du durch die Passen des Trainings. Änderungen an einer Passe speicherst du mit dem Haken, Rückgängig nimmt sie zurück.',
      'Die Seite des Trainings zeigt die Trefferbilder und die Liste der Passen; tippe auf eine Passe, um sie zu ändern. Beenden und Neue Passe sind unten.',
      'Beim Beenden eines Trainings wird erst nachgefragt, danach bleibst du auf dem Training.',
      'Auf hohen Scheiben (3 Spots übereinander) kannst du einen Pfeil auch neben der Scheibe ansetzen.',
      'Diese Liste der Neuerungen erscheint nach einem Update, und unter Einstellungen, „Neuigkeiten“.',
    ],
  },
];
