# ADRs

Short decision records for choices that had genuine considered-and-rejected alternatives
(MADR-lite: Context, Considered Options, Decision Outcome, Consequences). Files are named
`NNNN-topic.md`.

- [0001-django-drf-sqlite-backend.md](0001-django-drf-sqlite-backend.md): Django + DRF + SQLite instead of PocketBase, Supabase or Node. *accepted*
- [0002-vue-capacitor-instead-of-expo.md](0002-vue-capacitor-instead-of-expo.md): Vue 3 + Capacitor instead of Expo. *accepted*
- [0003-phone-converts-videos-before-upload.md](0003-phone-converts-videos-before-upload.md): the phone converts videos, the server does not. *accepted*
- [0004-merging-sessions.md](0004-merging-sessions.md): the server merges a coach's empty session with the archer's, by a rule on pairs. *accepted*
- [0005-sign-in-methods-are-separate.md](0005-sign-in-methods-are-separate.md): Google and email accounts are separate, no linking, no email matching. *accepted, linking part superseded by 0013*
- [0008-events-are-labels.md](0008-events-are-labels.md): a team training is a label on sessions, notes and media, not a shared session. *accepted*
- [0009-ordered-audience-scale.md](0009-ordered-audience-scale.md): one ordered scale `me` < `coaches` < `team` < `everyone`, a field per subject, one server filter. *accepted*
- [0010-push-via-fcm-http-v1.md](0010-push-via-fcm-http-v1.md): push through FCM's HTTP v1 API with our own few lines, sent after the commit, off without a key. *accepted*
- [0011-media-in-s3.md](0011-media-in-s3.md): uploads in a private S3 bucket, served by a redirect to a short-lived link. *accepted*
- [0012-push-on-ios-through-apns.md](0012-push-on-ios-through-apns.md): iPhones get push from the server through APNs directly, not through Firebase. *accepted*
- [0013-linking-sign-in-methods.md](0013-linking-sign-in-methods.md): email/password, Google and Apple can be linked to one account in Settings with a second proof; email changes are confirmed by a code. *accepted*
