// Log-in and sign-up: one card with two tabs, as in the mockup.
import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router';
import { Button, Card, ErrorBox, Field, cx } from '../components/ui';
import { ApiError } from '../lib/api';
import { fieldErrors, loginForm, signupForm, type FieldErrors } from '../lib/validation';
import { useAuth } from '../state/auth';

/** Only same-site paths, so `?next=` can't send people elsewhere (browsers read `/\x` as `//x`). */
function safeNext(next: string | null): string {
  return next && next.startsWith('/') && !next.startsWith('//') && !next.startsWith('/\\') ? next : '/home';
}

export function AuthPage({ mode }: { mode: 'login' | 'signup' }) {
  const { user, login, signup } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = safeNext(params.get('next'));
  const [form, setForm] = useState({ email: '', username: '', password: '' });
  const [errors, setErrors] = useState<FieldErrors<'email' | 'username' | 'password'>>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={next} replace />;

  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => {
    setForm((f) => ({ ...f, [k]: e.target.value }));
    setErrors((er) => ({ ...er, [k]: undefined }));
  };

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setFailure(null);
    const parsed = mode === 'signup' ? signupForm.safeParse(form) : loginForm.safeParse(form);
    if (!parsed.success) {
      setErrors(fieldErrors(parsed.error));
      return;
    }
    setBusy(true);
    try {
      if (mode === 'signup') {
        const d = parsed.data as { email: string; username: string; password: string };
        await signup(d.email, d.username, d.password);
      } else {
        await login(parsed.data.email, parsed.data.password);
      }
      navigate(next, { replace: true });
    } catch (err) {
      if (!(err instanceof ApiError)) setFailure('Something went wrong. Try again.');
      else if (err.code === 'email_taken') setErrors({ email: 'An account already uses this email. Log in instead.' });
      else if (err.code === 'username_taken') setErrors({ username: 'That username is taken. Try another.' });
      else if (err.code === 'invalid_credentials') setFailure('Wrong email or password.');
      else if (err.status === 429) setFailure('Too many attempts. Wait a minute and try again.');
      else if (err.code === 'invalid_input' && err.issues.length > 0) {
        const fe: Record<string, string> = {};
        for (const i of err.issues) fe[i.path.split('.').at(-1) ?? i.path] ??= i.message;
        setErrors(fe);
      } else setFailure(err.message);
    } finally {
      setBusy(false);
    }
  }

  const passwordLeft = 8 - form.password.length;
  const tab = (m: 'login' | 'signup', text: string) => (
    <Link
      to={`/${m}${params.get('next') ? `?next=${encodeURIComponent(next)}` : ''}`}
      aria-current={mode === m ? 'page' : undefined}
      className={cx('rounded-[5px] py-[7px] text-center text-[13px] font-medium no-underline', mode === m ? 'bg-panel2 text-ink' : 'text-muted hover:text-ink')}
    >
      {text}
    </Link>
  );

  return (
    <div className="flex justify-center px-4 py-14">
      <Card className="w-full max-w-[420px] px-8 py-[30px]">
        <h1 className="text-2xl font-bold">{mode === 'signup' ? 'Create your account' : 'Welcome back'}</h1>
        <div className="mt-[18px] mb-[22px] grid grid-cols-2 rounded-[7px] border border-line bg-bg2 p-[3px]">
          {tab('login', 'Log in')}
          {tab('signup', 'Sign up')}
        </div>
        {failure && (
          <div className="mb-[18px]">
            <ErrorBox>{failure}</ErrorBox>
          </div>
        )}
        <form onSubmit={onSubmit} noValidate>
          <Field id="email" label="Email" type="email" autoComplete="email" value={form.email} onChange={set('email')} error={errors.email} maxLength={254} required />
          {mode === 'signup' && (
            <Field
              id="username"
              label="Username"
              autoComplete="username"
              value={form.username}
              onChange={set('username')}
              error={errors.username}
              maxLength={20}
              hint="3–20 lowercase letters, digits or underscores. Shown to other players."
              required
            />
          )}
          <Field
            id="password"
            label="Password"
            type="password"
            autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
            value={form.password}
            onChange={set('password')}
            error={errors.password}
            maxLength={128}
            hint={
              mode === 'signup' ? (
                <>
                  At least 8 characters.{passwordLeft > 0 && form.password.length > 0 && <span className="text-bad"> {passwordLeft} more to go.</span>}
                </>
              ) : undefined
            }
            required
          />
          <Button type="submit" variant="primary" className="mt-1.5 w-full" disabled={busy}>
            {busy ? 'Please wait…' : mode === 'signup' ? 'Create account' : 'Log in'}
          </Button>
        </form>
        {mode === 'signup' && (
          <p className="mt-4 text-[11px] leading-relaxed text-muted">
            By creating an account you agree to the <Link to="/terms">Terms of Service</Link> and the <Link to="/privacy">Privacy Policy</Link>.
          </p>
        )}
      </Card>
    </div>
  );
}
