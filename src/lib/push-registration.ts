export type RegistrationFacts = {
  /** Built for push (Firebase on Android, always on iOS), on a phone, for the official server, which has a key. */
  available: boolean;
  signedIn: boolean;
  /** The notification permission was given (always true below Android 13). */
  granted: boolean;
};

/** Whether this phone should be known to the server. */
export function shouldRegister(facts: RegistrationFacts): boolean {
  return facts.available && facts.signedIn && facts.granted;
}

/** The body of `PUT /api/devices/`. `platform` is left out for Android, which is what servers before 0.38 mean. `replaces` is the token the phone had before, when Firebase gave it a new one. */
export function registrationBody(token: string, previous: string | null, appId: string, language: string, platform: 'android' | 'ios' = 'android') {
  return { token, app_id: appId, language, ...(platform === 'ios' ? { platform } : {}), ...(previous && previous !== token ? { replaces: previous } : {}) };
}
