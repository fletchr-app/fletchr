# Push notifications on iOS through APNs directly

status: proposed
date: 2026-12-04

## Context and Problem Statement

Android gets push through FCM ([0010](0010-push-via-fcm-http-v1.md)). The iPhone app needs it too (parity with Android). Firebase reaches iOS through APNs, so there are two ways: keep one channel (FCM) and wire Firebase into the iOS app, or let the server talk to Apple itself for iPhones.

## Considered Options

- **FCM for iOS too.** The server stays as it is. The iOS app needs the Firebase SDK in `AppDelegate`, a third app in the Firebase project, `GoogleService-Info.plist` as a build secret and an APNs key uploaded to Firebase. `@capacitor/push-notifications` returns the APNs token on iOS, not an FCM token, unless the Firebase SDK is added and wired in by hand, which we cannot try without a Mac except through a CI round trip.
- **APNs directly.** The plugin returns the APNs device token as it is. The server sends to `api.push.apple.com` over HTTP/2, signed with a provider token (ES256, the `.p8` key). No Google SDK in the iOS app and nothing sent to Google for iPhones. The server needs an HTTP/2 client.

## Decision Outcome

APNs directly, in the same shape as FCM: a small module `push/apns.py` next to `push/fcm.py`, sent after the commit with short timeouts, every failure caught and logged, devices that Apple calls gone deleted (410 `Unregistered`, 400 `BadDeviceToken`), push for iOS off unless the key is configured. A `Device` gets a `platform` (`android` or `ios`); `notify.py` picks the sender per device. The switches per type stay the same for both platforms.

## Consequences

- A new dependency for the server: `httpx` with HTTP/2 (`h2`), because `requests` speaks HTTP/1.1 only and APNs requires HTTP/2. `pyjwt[crypto]` is already there for the provider token.
- Two senders to keep in step (payload shape, error handling). The texts and the rules in `notify.py` are shared.
- iOS has no notification channels: a person cannot mute one type in the system settings, only through our switches.
- A self-hoster who wants iOS push needs their own Apple account and an app build of their own (the same as for Sign in with Apple); everybody else leaves it off.
- Apple's token is an address, like FCM's: it lets the server ask Apple to show a notification on that phone, nothing else.
