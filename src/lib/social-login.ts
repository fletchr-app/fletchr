import { SocialLogin } from '@capgo/capacitor-social-login';
import { Capacitor } from '@capacitor/core';

import { sha256Hex } from '@/lib/sha256';

// The plugin wrapper (a storage-style exception to "no Capacitor in lib", like token-storage.ts).
// The web client ID is a build setting and public; the server checks the token's audience against the same ID.
export const GOOGLE_WEB_CLIENT_ID: string = import.meta.env.VITE_GOOGLE_WEB_CLIENT_ID ?? '';

let ready: Promise<void> | null = null;

function initialise(): Promise<void> {
  // Each provider is set up on its own. Apple is iOS only; `useProperTokenExchange` hands the raw authorization code to the app,
  // which sends it to the server to revoke the Apple token when the account is deleted (the plugin does not use it itself).
  const apple = Capacitor.getPlatform() === 'ios' ? { apple: { useProperTokenExchange: true } } : {};
  ready ??= SocialLogin.initialize({ google: { webClientId: GOOGLE_WEB_CLIENT_ID }, ...apple }).catch((e) => {
    ready = null; // try again next time
    throw e;
  });
  return ready;
}

/** The person closed the account chooser: that is not an error. */
export function isCancelled(error: unknown): boolean {
  return typeof error === 'object' && error !== null && (error as { code?: unknown }).code === 'USER_CANCELLED';
}

/** The Google ID token of the account the person picks, or null when they cancel. Other failures throw. */
export async function googleIdToken(): Promise<string | null> {
  try {
    await initialise();
    const { result } = await SocialLogin.login({ provider: 'google', options: {} });
    if (result.responseType !== 'online' || !result.idToken) throw new Error('Google returned no ID token');
    return result.idToken;
  } catch (e) {
    if (isCancelled(e)) return null;
    throw e;
  }
}

export type AppleCredentials = {
  idToken: string;
  /** The random value of this sign-in; the token carries its SHA-256. The server gets this one. */
  nonce: string;
  /** Given name and family name, as Apple sends them on the first sign-in only (the plugin keeps them for later calls); '' when there is none. */
  name: string;
  /** One-time code, for the server to revoke the Apple token when the account is deleted; '' when the plugin gave none. */
  authorizationCode: string;
};

function randomNonce(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('');
}

/** The credentials of the Apple account the person picks, or null when they cancel. Other failures throw. */
export async function appleCredentials(): Promise<AppleCredentials | null> {
  try {
    await initialise();
    const nonce = randomNonce();
    // Apple wants the hash of the nonce; the plugin passes the string on unchanged.
    const { result } = await SocialLogin.login({ provider: 'apple', options: { scopes: ['name', 'email'], nonce: sha256Hex(nonce) } });
    if (!result.idToken) throw new Error('Apple returned no identity token');
    const name = [result.profile.givenName, result.profile.familyName].filter(Boolean).join(' ');
    return { idToken: result.idToken, nonce, name, authorizationCode: result.authorizationCode ?? '' };
  } catch (e) {
    if (isCancelled(e)) return null;
    throw e;
  }
}
