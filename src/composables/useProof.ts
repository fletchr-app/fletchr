import { Capacitor } from '@capacitor/core';
import { computed, onMounted, ref } from 'vue';
import { useI18n } from 'vue-i18n';

import { useAuth } from '@/composables/useAuth';
import { proofProvider, type SocialProvider } from '@/lib/proof-provider';
import { appleCredentials, googleIdToken } from '@/lib/social-login';

/**
 * What the server takes as the proof that it is the owner at the phone: the password, or for an account without one a fresh token of
 * Google or Apple. The Apple code is for the server to revoke the Apple token when the account is deleted.
 */
export type Proof =
  | { password: string }
  | { id_token: string }
  | { provider: 'apple'; id_token: string; nonce: string; authorization_code: string };

/** For the screens that ask for the password before they export or delete (privacy). An account made with Google or Apple has none. */
export function useProof() {
  const { api } = useAuth();
  const { t } = useI18n();
  const hasPassword = ref(true);
  const provider = ref<SocialProvider>('google');

  onMounted(async () => {
    try {
      const { data } = await api.GET('/api/me/');
      if (data) {
        hasPassword.value = data.has_password;
        provider.value = proofProvider(data.sign_in_providers, Capacitor.getPlatform());
      }
    } catch {
      // Offline: the password field stays, the request fails anyway.
    }
  });

  /** The line that tells a password-less person how they confirm, and the one for when that did not work. */
  const hint = computed(() => t(provider.value === 'apple' ? 'privacy.appleProof' : 'privacy.googleProof'));
  const failed = computed(() => t(provider.value === 'apple' ? 'privacy.appleFailed' : 'privacy.googleFailed'));

  /** The proof to send, or null when the person cancelled the Google or Apple sheet. */
  async function proof(password: string): Promise<Proof | null> {
    if (hasPassword.value) return { password };
    if (provider.value === 'apple') {
      const creds = await appleCredentials();
      return creds ? { provider: 'apple', id_token: creds.idToken, nonce: creds.nonce, authorization_code: creds.authorizationCode } : null;
    }
    const id_token = await googleIdToken();
    return id_token ? { id_token } : null;
  }

  return { hasPassword, hint, failed, proof };
}
