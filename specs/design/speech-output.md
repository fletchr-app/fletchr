# Read scores aloud

Status: implemented
Issue: #179

While ends are entered, the phone says each arrow and, on confirm, the end and the session total. The archer checks the entry without looking closely at the screen; it also helps with low vision.

## Decisions (2026-11-30)

- **Engine:** Android's text-to-speech through `@capacitor-community/text-to-speech` (native, offline with an installed voice). The Web Speech API in the WebView was left out: unreliable on Android.
- **When:** each arrow once it is set, and the end when it is confirmed ("Passe 4: 28, gesamt 112"). Not sorted per end.
- **Setting:** one switch "Read scores aloud" under Settings, Training. Off by default, kept on the device (`localStore`, key `readScores`), also without an account. What is said is fixed.
- **No mute button** on the end screen for now; the phone's media volume controls it.

## How

- `src/lib/speech.ts` returns message keys with numbers: `arrowCall` (value, X, miss), `changedShot` (the arrow to announce: a new one, or one moved into another ring; nothing for a removal, a renumbering or a move within the ring), `endCall`. Words in `speech.*` of the locales.
- `useSpeech` speaks in the app language (`de-DE`, `en-US`) with `QueueStrategy.Flush`, so a new call cuts off the one still speaking. Errors (no voice for the language) are ignored.
- `EndEditor` announces the changed arrow 400 ms after the last change, so dragging does not chatter; confirming cancels a pending arrow and says the end. Leaving the arrow entry stops speaking (`EndEntryView`).

## Limits

- Android plays text-to-speech on the media stream: the ringer's silent mode does not mute it, the media volume does. Following silent mode would need native code to read the ringer mode.
- Undo on an existing end announces the arrow whose score it restores.

## Later

- Voice input of scores (the other direction): separate issue if wanted.
- Calling out an end for target mates in competitions (#173).
