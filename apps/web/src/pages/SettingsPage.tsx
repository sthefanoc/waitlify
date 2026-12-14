import { useState, type ReactNode, type SubmitEvent } from 'react';
import { useAuth } from '../auth/auth-context';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { TextField } from '../components/ui/TextField';
import { usePageTitle } from '../hooks/usePageTitle';
import { ApiError } from '../lib/api';
import { changePassword, updateProfile } from '../lib/auth-api';
import { hasErrors, toFormErrors, type FormFieldErrors } from '../lib/form-errors';
import { PASSWORD_HINT } from '../lib/password';

function isExpiredSession(error: unknown): boolean {
  return error instanceof ApiError && error.isUnauthenticated;
}

interface SettingsSectionProps {
  id: string;
  title: string;
  description: string;
  children: ReactNode;
}

function SettingsSection({ id, title, description, children }: SettingsSectionProps) {
  return (
    <section
      aria-labelledby={id}
      className="grid gap-6 rounded-xl border border-slate-200 bg-white p-6 sm:p-8 lg:grid-cols-3"
    >
      <div>
        <h2 id={id} className="font-semibold">
          {title}
        </h2>
        <p className="mt-1 text-sm text-slate-600">{description}</p>
      </div>
      <div className="lg:col-span-2">{children}</div>
    </section>
  );
}

type ProfileField = 'first_name' | 'last_name';
const PROFILE_FIELDS: readonly ProfileField[] = ['first_name', 'last_name'];

function ProfileForm() {
  const { user, replaceUser, markSignedOut } = useAuth();
  const [firstName, setFirstName] = useState(user?.first_name ?? '');
  const [lastName, setLastName] = useState(user?.last_name ?? '');
  const [fieldErrors, setFieldErrors] = useState<FormFieldErrors<ProfileField>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setSaved(false);
    setFormError(null);
    setFieldErrors({});
    try {
      const updated = await updateProfile({
        first_name: firstName.trim(),
        last_name: lastName.trim(),
      });
      replaceUser(updated);
      setFirstName(updated.first_name);
      setLastName(updated.last_name);
      setSaved(true);
    } catch (error) {
      if (isExpiredSession(error)) {
        markSignedOut();
        return;
      }
      const errors = toFormErrors(error, PROFILE_FIELDS);
      setFieldErrors(errors.fields);
      setFormError(errors.form);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      noValidate
      onSubmit={(event) => {
        void handleSubmit(event);
      }}
      className="space-y-5"
    >
      {formError ? <Alert tone="error">{formError}</Alert> : null}
      {saved ? <Alert tone="success">Profile updated.</Alert> : null}
      <div className="grid gap-5 sm:grid-cols-2">
        <TextField
          label="First name"
          name="first_name"
          autoComplete="given-name"
          maxLength={150}
          value={firstName}
          errors={fieldErrors.first_name}
          onChange={(event) => {
            setFirstName(event.target.value);
            setSaved(false);
          }}
        />
        <TextField
          label="Last name"
          name="last_name"
          autoComplete="family-name"
          maxLength={150}
          value={lastName}
          errors={fieldErrors.last_name}
          onChange={(event) => {
            setLastName(event.target.value);
            setSaved(false);
          }}
        />
      </div>
      <TextField
        label="Email"
        type="email"
        name="email"
        value={user?.email ?? ''}
        readOnly
        disabled
        hint="Your email address is your sign-in identity and cannot be changed yet."
      />
      <div className="flex justify-end">
        <Button type="submit" loading={submitting} loadingLabel="Saving…">
          Save profile
        </Button>
      </div>
    </form>
  );
}

type PasswordField = 'current_password' | 'new_password' | 'confirm_password';
const PASSWORD_SERVER_FIELDS: readonly PasswordField[] = ['current_password', 'new_password'];

function PasswordForm() {
  const { markSignedOut } = useAuth();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [fieldErrors, setFieldErrors] = useState<FormFieldErrors<PasswordField>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const clientErrors: FormFieldErrors<PasswordField> = {};
    if (!current) {
      clientErrors.current_password = ['Enter your current password.'];
    }
    if (!next) {
      clientErrors.new_password = ['Choose a new password.'];
    }
    if (next && confirm !== next) {
      clientErrors.confirm_password = ['Passwords do not match.'];
    }
    setSaved(false);
    setFormError(null);
    setFieldErrors(clientErrors);
    if (hasErrors(clientErrors)) {
      return;
    }

    setSubmitting(true);
    try {
      await changePassword({ current_password: current, new_password: next });
      setCurrent('');
      setNext('');
      setConfirm('');
      setSaved(true);
    } catch (error) {
      if (isExpiredSession(error)) {
        markSignedOut();
        return;
      }
      const errors = toFormErrors(error, PASSWORD_SERVER_FIELDS);
      setFieldErrors(errors.fields);
      setFormError(errors.form);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      noValidate
      onSubmit={(event) => {
        void handleSubmit(event);
      }}
      className="space-y-5"
    >
      {formError ? <Alert tone="error">{formError}</Alert> : null}
      {saved ? (
        <Alert tone="success">
          Password changed. You remain signed in here; other sessions have been signed out.
        </Alert>
      ) : null}
      <TextField
        label="Current password"
        type="password"
        name="current_password"
        autoComplete="current-password"
        required
        maxLength={128}
        value={current}
        errors={fieldErrors.current_password}
        onChange={(event) => {
          setCurrent(event.target.value);
        }}
      />
      <TextField
        label="New password"
        type="password"
        name="new_password"
        autoComplete="new-password"
        required
        revealable
        maxLength={128}
        hint={PASSWORD_HINT}
        value={next}
        errors={fieldErrors.new_password}
        onChange={(event) => {
          setNext(event.target.value);
        }}
      />
      <TextField
        label="Confirm new password"
        type="password"
        name="confirm_password"
        autoComplete="new-password"
        required
        maxLength={128}
        value={confirm}
        errors={fieldErrors.confirm_password}
        onChange={(event) => {
          setConfirm(event.target.value);
        }}
      />
      <div className="flex justify-end">
        <Button type="submit" loading={submitting} loadingLabel="Updating…">
          Change password
        </Button>
      </div>
    </form>
  );
}

export function SettingsPage() {
  usePageTitle('Settings');
  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Account settings</h1>
        <p className="mt-2 text-slate-600">Manage your profile and keep your account secure.</p>
      </header>
      <SettingsSection
        id="profile-heading"
        title="Profile"
        description="How your name appears across Waitlify."
      >
        <ProfileForm />
      </SettingsSection>
      <SettingsSection
        id="password-heading"
        title="Password"
        description="Changing your password signs out every other session."
      >
        <PasswordForm />
      </SettingsSection>
    </div>
  );
}
