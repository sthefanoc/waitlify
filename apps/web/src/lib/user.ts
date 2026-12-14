import type { User } from './auth-api';

/** Full name when known, otherwise the email address. */
export function displayName(user: User | null): string {
  if (!user) {
    return '';
  }
  const fullName = `${user.first_name} ${user.last_name}`.trim();
  return fullName || user.email;
}

/** First name when known, otherwise {@link displayName}. */
export function greetingName(user: User | null): string {
  const firstName = user?.first_name.trim() ?? '';
  return firstName !== '' ? firstName : displayName(user);
}
