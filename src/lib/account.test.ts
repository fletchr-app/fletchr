import assert from 'node:assert/strict';
import { test } from 'vitest';

import { emailAddressError, newPasswordError, passwordFormError } from './account.ts';

test('a password change needs the current password, a long enough new one, twice, and different', () => {
  assert.equal(passwordFormError('old-password', 'new-password-1', 'new-password-1'), null);
  assert.equal(passwordFormError('', 'new-password-1', 'new-password-1')!.key, 'account.errors.currentRequired');
  assert.deepEqual(passwordFormError('old', 'short', 'short'), { key: 'account.errors.passwordShort', params: { n: 8 } });
  assert.equal(passwordFormError('old-password', 'new-password-1', 'new-password-2')!.key, 'account.errors.notSame');
  assert.equal(passwordFormError('same-password', 'same-password', 'same-password')!.key, 'account.errors.sameAsOld');
});

test('an email change needs a different, plausible address', () => {
  assert.equal(emailAddressError('new@x.test', 'old@x.test'), null);
  assert.equal(emailAddressError(' New@X.test ', 'old@x.test'), null);
  assert.equal(emailAddressError('nope', 'old@x.test')!.key, 'account.errors.emailInvalid');
  assert.equal(emailAddressError('OLD@x.test', 'old@x.test')!.key, 'account.errors.emailSame');
});

test('a reset needs a long enough new password, typed twice', () => {
  assert.equal(newPasswordError('new-password-1', 'new-password-1'), null);
  assert.deepEqual(newPasswordError('short', 'short'), { key: 'account.errors.passwordShort', params: { n: 8 } });
  assert.equal(newPasswordError('new-password-1', 'new-password-2')!.key, 'account.errors.notSame');
});
