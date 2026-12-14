import { useState, type SubmitEvent } from 'react';
import { Link, useNavigate } from 'react-router';
import type { AuthLocationState } from '../auth/location-state';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { textLink } from '../components/ui/styles';
import { TextField } from '../components/ui/TextField';
import { usePageTitle } from '../hooks/usePageTitle';
import { register } from '../lib/auth-api';
import {
  hasErrors,
  isPlausibleEmail,
  toFormErrors,
  type FormFieldErrors,
} from '../lib/form-errors';
import { PASSWORD_HINT } from '../lib/password';
import { AuthCard } from '../layouts/AuthCard';

type Field = 'first_name' | 'last_name' | 'email' | 'password' | 'confirm_password';
const SERVER_FIELDS: readonly Field[] = ['first_name', 'last_name', 'email', 'password'];

interface RegisterValues {
  first_name: string;
  last_name: string;
  email: string;
  password: string;
  confirm_password: string;
}

const EMPTY: RegisterValues = {
  first_name: '',
  last_name: '',
  email: '',
  password: '',
  confirm_password: '',
};

function validate(values: RegisterValues): FormFieldErrors<Field> {
  const errors: FormFieldErrors<Field> = {};
  if (!values.email.trim()) {
    errors.email = ['Enter your email address.'];
  } else if (!isPlausibleEmail(values.email)) {
    errors.email = ['Enter a valid email address.'];
  }
  if (!values.password) {
    errors.password = ['Choose a password.'];
  }
  if (values.password && values.confirm_password !== values.password) {
    errors.confirm_password = ['Passwords do not match.'];
  }
  return errors;
}

export function RegisterPage() {
  usePageTitle('Create account');
  const navigate = useNavigate();
  const [values, setValues] = useState<RegisterValues>(EMPTY);
  const [fieldErrors, setFieldErrors] = useState<FormFieldErrors<Field>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function update(field: Field) {
    return (event: { target: { value: string } }) => {
      setValues((current) => ({ ...current, [field]: event.target.value }));
    };
  }

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const clientErrors = validate(values);
    setFormError(null);
    setFieldErrors(clientErrors);
    if (hasErrors(clientErrors)) {
      return;
    }

    setSubmitting(true);
    const email = values.email.trim();
    try {
      // The API answers the same way whether or not the address is already registered
      // and never signs the caller in, so the next step is always the sign-in page.
      const detail = await register({
        email,
        password: values.password,
        first_name: values.first_name.trim(),
        last_name: values.last_name.trim(),
      });
      const state: AuthLocationState = { notice: detail, email };
      void navigate('/login', { state });
    } catch (error) {
      const errors = toFormErrors(error, SERVER_FIELDS);
      setFieldErrors(errors.fields);
      setFormError(errors.form);
      setSubmitting(false);
    }
  }

  return (
    <AuthCard
      title="Create your account"
      description="Start collecting sign-ups for your next launch."
      footer={
        <>
          Already have an account?{' '}
          <Link to="/login" className={textLink}>
            Sign in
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
        {formError ? <Alert tone="error">{formError}</Alert> : null}

        <div className="grid gap-5 sm:grid-cols-2">
          <TextField
            label="First name"
            name="first_name"
            autoComplete="given-name"
            maxLength={150}
            value={values.first_name}
            errors={fieldErrors.first_name}
            onChange={update('first_name')}
          />
          <TextField
            label="Last name"
            name="last_name"
            autoComplete="family-name"
            maxLength={150}
            value={values.last_name}
            errors={fieldErrors.last_name}
            onChange={update('last_name')}
          />
        </div>

        <TextField
          label="Email"
          type="email"
          name="email"
          autoComplete="email"
          inputMode="email"
          required
          maxLength={254}
          value={values.email}
          errors={fieldErrors.email}
          onChange={update('email')}
        />

        <TextField
          label="Password"
          type="password"
          name="password"
          autoComplete="new-password"
          required
          revealable
          maxLength={128}
          hint={PASSWORD_HINT}
          value={values.password}
          errors={fieldErrors.password}
          onChange={update('password')}
        />

        <TextField
          label="Confirm password"
          type="password"
          name="confirm_password"
          autoComplete="new-password"
          required
          maxLength={128}
          value={values.confirm_password}
          errors={fieldErrors.confirm_password}
          onChange={update('confirm_password')}
        />

        <Button type="submit" fullWidth loading={submitting} loadingLabel="Creating account…">
          Create account
        </Button>
      </form>
    </AuthCard>
  );
}
