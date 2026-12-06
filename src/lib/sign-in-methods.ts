// Which sign-in methods the account screen shows and what each row offers (ADR 0013). No Vue, no Capacitor: the screen passes
// in which providers have a button on this phone.
import type { SocialProvider } from '@/lib/proof-provider';

export const PROVIDERS: readonly SocialProvider[] = ['google', 'apple'];

export type Account = { has_password: boolean; sign_in_providers: readonly string[] };
export type Available = Record<SocialProvider, boolean>;

export type ProviderRow = {
  provider: SocialProvider;
  linked: boolean;
  /** Not linked and this phone has a button for it. */
  canLink: boolean;
  /** Linked and not the last way in. */
  canRemove: boolean;
};

/** One row per provider that is linked or could be linked on this phone. */
export function providerRows(account: Account, available: Available): ProviderRow[] {
  const linked = (p: SocialProvider) => account.sign_in_providers.includes(p);
  const ways = (account.has_password ? 1 : 0) + PROVIDERS.filter(linked).length;
  return PROVIDERS.filter((p) => linked(p) || available[p]).map((provider) => ({
    provider,
    linked: linked(provider),
    canLink: !linked(provider) && available[provider],
    canRemove: linked(provider) && ways > 1,
  }));
}

/**
 * The provider whose fresh token proves a password-less account on this phone: one that is linked and has a button here, Apple first
 * on an iPhone. Null when there is none (an Apple-only account on Android): the screen can then change nothing.
 */
export function proofProviderHere(account: Account, available: Available): SocialProvider | null {
  if (account.has_password) return null;
  const usable = PROVIDERS.filter((p) => account.sign_in_providers.includes(p) && available[p]);
  return usable.includes('apple') ? 'apple' : (usable[0] ?? null);
}

/** Apple's hidden addresses: mail reaches them only when the server's domain is registered with Apple. */
export function isRelayAddress(email: string): boolean {
  return email.toLowerCase().endsWith('@privaterelay.appleid.com');
}
