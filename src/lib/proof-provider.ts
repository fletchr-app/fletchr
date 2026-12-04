export type SocialProvider = 'google' | 'apple';

/** Which provider confirms a password-less account at this phone: Apple on an iPhone when the account has it, else Google, else whatever it has. */
export function proofProvider(providers: readonly string[], platform: string): SocialProvider {
  if (providers.includes('apple') && platform === 'ios') return 'apple';
  if (providers.includes('google')) return 'google';
  return providers.includes('apple') ? 'apple' : 'google';
}

/** The names of the providers of an account, for a sentence ("Google", "Apple", "Google and Apple"); the account page. */
export function providerNames(providers: readonly string[]): string[] {
  return providers.filter((p): p is SocialProvider => p === 'google' || p === 'apple').map((p) => (p === 'apple' ? 'Apple' : 'Google'));
}
