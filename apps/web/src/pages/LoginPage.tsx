import { useState, type SubmitEvent } from 'react';
import { Link, useLocation } from 'react-router';
import { useAuth } from '../auth/auth-context';
import { readAuthState } from '../auth/location-state';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { textLink } from '../components/ui/styles';
import { TextField } from '../components/ui/TextField';
import { usePageTitle } from '../hooks/usePageTitle';
import { hasErrors, toFormErrors, type FormFieldErrors } from '../lib/form-errors';
import { AuthCard } from '../layouts/AuthCard';

type Field = 'email' | 'password';
const FIELDS: readonly Field[] = ['email', 'password'];

export function LoginPage() {
  usePageTitle('Sign in');
  const { signIn } = useAuth();
  const location = useLocation();
  const { notice, email: initialEmail } = readAuthState(location.state);

  const [email, setEmail] = useState(initialEmail ?? '');
  const [password, setPassword] = useState('');
  const [fieldErrors, setFieldErrors] = useState<FormFieldErrors<Field>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();

    const clientErrors: FormFieldErrors<Field> = {};
    if (!email.trim()) {
      clientErrors.email = ['Enter your email address.'];
    }
    if (!password) {
      clientErrors.password = ['Enter your password.'];
    }
    setFormError(null);
    setFieldErrors(clientErrors);
    if (hasErrors(clientErrors)) {
      return;
    }

    setSubmitting(true);
    try {
      // On success the GuestOnly guard redirects to the requested page or the dashboard.
      await signIn({ email: email.trim(), password });
    } catch (error) {
      const errors = toFormErrors(error, FIELDS);
      setFieldErrors(errors.fields);
      setFormError(errors.form);
      setPassword('');
      setSubmitting(false);
    }
  }

  return (
    <AuthCard
      title="Sign in to Waitlify"
      description="Welcome back. Enter your details to continue."
      footer={
        <>
          New to Waitlify?{' '}
          <Link to="/register" className={textLink}>
            Create an account
          </Link>
        </>
      }
    >
      <form
        noValidate
        onSubmit={(event) => {
          void handleSubmit(event);
        }}
        className="space-y-5"
      >
        {notice ? <Alert tone="info">{notice}</Alert> : null}
        {formError ? <Alert tone="error">{formError}</Alert> : null}

        <TextField
          label="Email"
          type="email"
          name="email"
          autoComplete="email"
          inputMode="email"
          required
          value={email}
          errors={fieldErrors.email}
          onChange={(event) => {
            setEmail(event.target.value);
          }}
        />

        <div>
          <TextField
            label="Password"
            type="password"
            name="password"
            autoComplete="current-password"
            required
            revealable
            value={password}
            errors={fieldErrors.password}
            onChange={(event) => {
              setPassword(event.target.value);
            }}
          />
          <p className="mt-2 text-right text-sm">
            <Link to="/forgot-password" className={textLink}>
              Forgot your password?
            </Link>
          </p>
        </div>

        <Button type="submit" fullWidth loading={submitting} loadingLabel="Signing in…">
          Sign in
        </Button>
      </form>
    </AuthCard>
  );
}
