import { useState } from 'react';
import { AlertCircle, ArrowLeft, Eye, EyeOff, Loader2, PlayCircle } from 'lucide-react';
import { api, type AuthResponse } from '../lib/api';

interface AuthViewProps {
  onAuthenticated: (auth: AuthResponse) => void;
  onBackToLanding?: () => void;
  initialMode?: 'login' | 'register';
}

const AUTH_BARS = [24, 42, 64, 38, 76, 52, 86, 48, 70, 34, 58, 28];

export function AuthView({ onAuthenticated, onBackToLanding, initialMode = 'login' }: AuthViewProps) {
  const [mode, setMode] = useState<'login' | 'register'>(initialMode);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  const [busy, setBusy] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const switchMode = (next: 'login' | 'register') => {
    setMode(next);
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const trimmedEmail = email.trim().toLowerCase();
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      setError('Please enter a valid email address.');
      return;
    }

    if (mode === 'register') {
      if (fullName.trim().length < 2) {
        setError('Please enter your full name.');
        return;
      }
      if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
        setError('Password must be at least 8 characters and include a letter and a number.');
        return;
      }
      if (password !== confirmPassword) {
        setError('Passwords do not match.');
        return;
      }
    } else if (!password) {
      setError('Please enter your password.');
      return;
    }

    setBusy(true);
    try {
      const res =
        mode === 'register'
          ? await api.register({
              full_name: fullName.trim(),
              email: trimmedEmail,
              password,
              confirm_password: confirmPassword,
            })
          : await api.login({ email: trimmedEmail, password });
      onAuthenticated(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleDemo = async () => {
    setError(null);
    setDemoBusy(true);
    try {
      const res = await api.loginDemo();
      onAuthenticated(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to start demo session.');
    } finally {
      setDemoBusy(false);
    }
  };

  return (
    <div className="auth-shell">
      {/* Left 50% — Branding */}
      <div className="auth-aside">
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
          <div
            style={{ display: 'flex', alignItems: 'center', gap: 11, cursor: onBackToLanding ? 'pointer' : 'default' }}
            onClick={onBackToLanding}
          >
            <div className="brand-mark" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                <circle cx="12" cy="12" r="7.5" stroke="#6475D9" strokeWidth="2.4" />
                <circle cx="12" cy="12" r="2.6" fill="#F2F2F3" />
                <path d="M18.2 5.8 L21 3" stroke="#7888EB" strokeWidth="2.2" strokeLinecap="round" />
              </svg>
            </div>
            <div className="brand-wordmark">
              <div className="brand-name">
                Orato<span> AI</span>
              </div>
              <div className="brand-tag">Speech Studio</div>
            </div>
          </div>

          {onBackToLanding && (
            <button type="button" className="btn btn-ghost btn-sm" onClick={onBackToLanding}>
              <ArrowLeft size={14} /> Home
            </button>
          )}
        </div>

        <div className="auth-aside-center">
          <h1 className="auth-brand-title">
            Measure delivery. Refine every word.
          </h1>
          <p className="auth-brand-copy">
            Private, structured speech evaluation with multilingual transcription and AI coaching.
          </p>

          <div className="auth-visual" aria-hidden="true">
            {AUTH_BARS.map((h, i) => (
              <span
                key={i}
                style={{
                  height: `${h}px`,
                  background: i >= 3 && i <= 8 ? 'var(--accent)' : '#2B2B34',
                }}
              />
            ))}
          </div>
        </div>

        <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
          Orato AI &middot; Speech Intelligence &amp; Coaching
        </div>
      </div>

      {/* Right 50% — Authentication */}
      <div className="auth-main">
        <div className="auth-card">
          <div>
            <h2 style={{ fontSize: '1.4rem', marginBottom: 4 }}>
              {mode === 'login' ? 'Welcome back' : 'Create an account'}
            </h2>
            <p style={{ color: 'var(--text-muted)', fontSize: '0.84rem' }}>
              {mode === 'login'
                ? 'Sign in to access your private evaluation workspace.'
                : 'Register to keep your own evaluation history and progress.'}
            </p>
          </div>

          {error && (
            <div className="banner banner-error">
              <AlertCircle size={15} style={{ flexShrink: 0, marginTop: 1 }} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {mode === 'register' && (
              <div>
                <label className="field-label" htmlFor="auth-name">Full Name</label>
                <input
                  id="auth-name"
                  className="input"
                  placeholder="Enter your full name"
                  autoComplete="name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  disabled={busy || demoBusy}
                  required
                />
              </div>
            )}

            <div>
              <label className="field-label" htmlFor="auth-email">Email Address</label>
              <input
                id="auth-email"
                type="email"
                className="input"
                placeholder="you@example.com"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={busy || demoBusy}
                required
              />
            </div>

            <div>
              <label className="field-label" htmlFor="auth-password">Password</label>
              <div style={{ position: 'relative' }}>
                <input
                  id="auth-password"
                  type={showPassword ? 'text' : 'password'}
                  className="input"
                  style={{ paddingRight: 38 }}
                  placeholder={mode === 'register' ? 'Min 8 characters, letter & number' : 'Enter your password'}
                  autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={busy || demoBusy}
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  style={{
                    position: 'absolute',
                    right: 8,
                    top: '50%',
                    transform: 'translateY(-50%)',
                    background: 'transparent',
                    border: 'none',
                    color: 'var(--text-muted)',
                    cursor: 'pointer',
                    padding: 4,
                    display: 'inline-flex',
                  }}
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </div>

            {mode === 'register' && (
              <div>
                <label className="field-label" htmlFor="auth-confirm">Confirm Password</label>
                <input
                  id="auth-confirm"
                  type={showPassword ? 'text' : 'password'}
                  className="input"
                  placeholder="Re-enter your password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  disabled={busy || demoBusy}
                  required
                />
              </div>
            )}

            <button
              type="submit"
              className="btn btn-primary btn-lg"
              style={{ width: '100%', marginTop: 4 }}
              disabled={busy || demoBusy}
            >
              {busy ? (
                <><Loader2 size={15} className="spin" /> {mode === 'login' ? 'Logging in...' : 'Creating account...'}</>
              ) : mode === 'login' ? (
                'Login'
              ) : (
                'Create Account'
              )}
            </button>
          </form>

          <div style={{ textAlign: 'center', fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
            {mode === 'login' ? (
              <>
                New to Orato AI?{' '}
                <button
                  type="button"
                  className="link-btn"
                  onClick={() => switchMode('register')}
                  disabled={busy || demoBusy}
                >
                  Create Account
                </button>
              </>
            ) : (
              <>
                Already have an account?{' '}
                <button
                  type="button"
                  className="link-btn"
                  onClick={() => switchMode('login')}
                  disabled={busy || demoBusy}
                >
                  Login
                </button>
              </>
            )}
          </div>

          <div className="auth-divider">or</div>

          <button
            type="button"
            className="btn btn-secondary btn-lg"
            style={{ width: '100%' }}
            onClick={handleDemo}
            disabled={busy || demoBusy}
          >
            {demoBusy ? (
              <><Loader2 size={15} className="spin" /> Opening Demo...</>
            ) : (
              <><PlayCircle size={15} color="var(--teal-light)" /> Continue as Demo</>
            )}
          </button>

          <p style={{ fontSize: '0.73rem', color: 'var(--text-muted)', textAlign: 'center', lineHeight: 1.5 }}>
            Opens an isolated demo workspace starting empty. Deletions are disabled in Demo Mode.
          </p>
        </div>
      </div>
    </div>
  );
}
