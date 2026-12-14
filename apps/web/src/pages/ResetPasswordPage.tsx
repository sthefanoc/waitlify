import { useEffect, useState, type SubmitEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router';
import type { AuthLocationState } from '../auth/location-state';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { textLink } from '../components/ui/styles';
import { TextField } from '../components/ui/TextField';
import { usePageTitle } from '../hooks/usePageTitle';
import { useReferrerPolicy } from '../hooks/useReferrerPolicy';
import { confirmPasswordReset } from '../lib/auth-api';
import { hasErrors, toFormErrors, type FormFieldErrors } from '../lib/form-errors';
import { PASSWORD_HINT } from '../lib/password';
import { AuthCard } from '../layouts/AuthCard';

export const RESET_PASSWORD_PATH = '/reset-password';
export const RESET_SUCCESS_NOTICE = 'Your password has been reset. Sign in with your new password.';

type Field = 'new_password' | 'confirm_password';
const SERVER_FIELDS: readonly Field[] = ['new_password'];

interface ResetLink {
  uid: string;
  token: string;
}

/**
 * Completes a password reset from the emailed `/reset-password/:uid/:token` link.
 *
 * The link is a bearer secret, so this page:
 * - copies `uid` and `token` into memory on first render and immediately replaces the
 *   history entry with `/reset-password`, removing them from the address bar, history,
 *   and the `Referer` of every later request;
 * - sets `<meta name="referrer" content="no-referrer">` while mounted;
 * - loads no third-party resources and never logs or displays the values.
 */
export function ResetPasswordPage() {
  usePageTitle('Choose a new password');
  useReferrerPolicy('no-referrer');

  const params = useParams();
  const navigate = useNavigate();
  const [link] = useState<ResetLink | null>(() =>
    params.uid && params.token ? { uid: params.uid, token: params.token } : null,
  );
  const linkInUrl = params.uid !== undefined || params.token !== undefined;

  useEffect(() => {
    if (linkInUrl) {
      void navigate(RESET_PASSWORD_PATH, { replace: true });
    }
  }, [linkInUrl, navigate]);

  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [fieldErrors, setFieldErrors] = useState<FormFieldErrors<Field>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!link) {
      return;
    }
    const clientErrors: FormFieldErrors<Field> = {};
    if (!password) {
      clientErrors.new_password = ['Choose a new password.'];
    }
    if (password && confirm !== password) {
      clientErrors.confirm_password = ['Passwords do not match.'];
    }
    setFormError(null);
    setFieldErrors(clientErrors);
    if (hasErrors(clientErrors)) {
      return;
    }

    setSubmitting(true);
    try {
      await confirmPasswordReset({ uid: link.uid, token: link.token, new_password: password });
      const state: AuthLocationState = { notice: RESET_SUCCESS_NOTICE };
      void navigate('/login', { replace: true, state });
    } catch (error) {
      const errors = toFormErrors(error, SERVER_FIELDS);
      setFieldErrors(errors.fields);
      setFormError(errors.form);
      setSubmitting(false);
    }
  }

  const requestNewLink = (
    <Link to="/forgot-password" className={textLink}>
      Request a new reset link
    </Link>
  );

  if (!link) {
    return (
      <AuthCard
        title="Reset link unavailable"
        footer={
          <Link to="/login" className={textLink}>
            Back to sign in
          </Link>
        }
      >
        <Alert tone="error">
          This password reset link is incomplete or has already been used. Open the latest link from
          your email, or request a new one.
        </Alert>
        <p className="mt-4 text-sm">{requestNewLink}</p>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title="Choose a new password"
      description="Signing in again will be required on all of your devices."
      footer={requestNewLink}
    >
      <form
        noValidate
        onSubmit={(event) => {
          void handleSubmit(event);
        }}
        className="space-y-5"
      >
        {formError ? <Alert tone="error">{formError}</Alert> : null}
        <TextField
          label="New password"
          type="password"
          name="new_password"
          autoComplete="new-password"
          required
          revealable
          maxLength={128}
          hint={PASSWORD_HINT}
          value={password}
          errors={fieldErrors.new_password}
          onChange={(event) => {
            setPassword(event.target.value);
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
        <Button type="submit" fullWidth loading={submitting} loadingLabel="Saving…">
          Reset password
        </Button>
      </form>
    </AuthCard>
  );
}
