# iOS without an Apple device

Status: planned (not set up); plan: [2026-12-04-ios-build.md](../plans/2026-12-04-ios-build.md)
Date: 2026-10-23
Updated: 2026-12-04

- **Builds**: Capacitor's iOS project needs Xcode, so it has to be built on macOS. Without a Mac, use a macOS CI runner (e.g. GitHub Actions `macos` runners or Codemagic) that runs `npx cap sync ios`, builds and uploads to App Store Connect. Not set up yet; `ios/` does not exist until `npx cap add ios` is run on a Mac or in CI. Check the runners' current free quota and prices before relying on this.
- **Account**: an Apple Developer account ($99/year) is required for TestFlight and the App Store; enrolment works in the browser.
- **Testing**: an archer or coach with an iPhone tests through TestFlight and provides the App Store screenshots.
- **Sign-in**: an app in the App Store that offers Google sign-in must also offer Sign in with Apple, which is planned; Google sign-in exists on Android since #78 (plugin `@capgo/capacitor-social-login`, which also does Sign in with Apple, so the same plugin serves iOS); Sign in with Apple is a follow-up issue ([hosting-backups-cost.md](hosting-backups-cost.md)).
- **Fallback**: the web app would be installable on iPhones from Safari ("Add to Home Screen") and work like an app. That needs a public web app, which is not planned for now ([stack.md](stack.md)), and the video conversion is a native Android plugin, so a browser build cannot convert clips. Not tested.
- **Order**: Android only at first (mobile app only, no public web app), Android is testable on your own devices; the iOS store app follows once an iPhone tester is available. An iPhone (SE) is available since 2026-12-04. It is one codebase, but iOS still needs a native video conversion plugin, Sign in with Apple and push through APNs; see the plan.
