import { useState, type SubmitEvent } from 'react';
import { Link } from 'react-router';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { textLink } from '../components/ui/styles';
import { TextField } from '../components/ui/TextField';
import { usePageTitle } from '../hooks/usePageTitle';
import { requestPasswordReset } from '../lib/auth-api';
import {
  hasErrors,
  isPlausibleEmail,
  toFormErrors,
  type FormFieldErrors,
} from '../lib/form-errors';
import { AuthCard } from '../layouts/AuthCard';

type Field = 'email';
const FIELDS: readonly Field[] = ['email'];

export function ForgotPasswordPage() {
  usePageTitle('Reset your password');
  const [email, setEmail] = useState('');
  const [fieldErrors, setFieldErrors] = useState<FormFieldErrors<Field>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [confirmation, setConfirmation] = useState<string | null>(null);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const clientErrors: FormFieldErrors<Field> = {};
    if (!email.trim()) {
      clientErrors.email = ['Enter your email address.'];
    } else if (!isPlausibleEmail(email)) {
      clientErrors.email = ['Enter a valid email address.'];
    }
    setFormError(null);
    setFieldErrors(clientErrors);
    if (hasErrors(clientErrors)) {
      return;
    }

    setSubmitting(true);
    try {
      setConfirmation(await requestPasswordReset(email.trim()));
    } catch (error) {
      const errors = toFormErrors(error, FIELDS);
      setFieldErrors(errors.fields);
      setFormError(errors.form);
    } finally {
      setSubmitting(false);
    }
  }

  const backToSignIn = (
    <Link to="/login" className={textLink}>
      Back to sign in
    </Link>
  );

  if (confirmation) {
    return (
      <AuthCard title="Check your email" footer={backToSignIn}>
        <Alert tone="success">{confirmation}</Alert>
        <p className="mt-4 text-sm text-slate-600">
          The link expires after a short time. If nothing arrives, check your spam folder or{' '}
          <button
            type="button"
            className={textLink}
            onClick={() => {
              setConfirmation(null);
            }}
          >
            try again
          </button>
          .
        </p>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title="Reset your password"
      description="Enter the email address for your account and we will send you a reset link."
      footer={backToSignIn}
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
          label="Email"
          type="email"
          name="email"
          autoComplete="email"
          inputMode="email"
          required
          maxLength={254}
          value={email}
          errors={fieldErrors.email}
          onChange={(event) => {
            setEmail(event.target.value);
          }}
        />
        <Button type="submit" fullWidth loading={submitting} loadingLabel="Sending link…">
          Send reset link
        </Button>
      </form>
    </AuthCard>
  );
}
