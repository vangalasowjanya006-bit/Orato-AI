import { lazy, Suspense, useCallback, useEffect, useState } from 'react';
import {
  LayoutDashboard,
  Mic,
  Compass,
  BarChart3,
  History,
  TrendingUp,
  Settings,
  Menu,
  X,
  Plus,
  LogOut,
  Loader2,
} from 'lucide-react';
import { AuthView } from './components/AuthView';
import { DashboardView } from './components/DashboardView';
import { EvaluationView } from './components/EvaluationView';
import { LandingView } from './components/LandingView';
import { ToastStack, type ToastItem } from './components/ui/Toast';
const PracticeView = lazy(() => import('./components/PracticeView').then((m) => ({ default: m.PracticeView })));
const ResultsView = lazy(() => import('./components/ResultsView').then((m) => ({ default: m.ResultsView })));
const AnalyticsView = lazy(() => import('./components/AnalyticsView').then((m) => ({ default: m.AnalyticsView })));
const HistoryView = lazy(() => import('./components/HistoryView').then((m) => ({ default: m.HistoryView })));
const LearningView = lazy(() => import('./components/LearningView').then((m) => ({ default: m.LearningView })));
const SettingsView = lazy(() => import('./components/SettingsView').then((m) => ({ default: m.SettingsView })));
import {
  api,
  getAuthToken,
  setAuthToken,
  setUnauthorizedHandler,
  type AuthResponse,
  type AuthUser,
} from './lib/api';
import type {
  AppRoute,
  EvaluationRecord,
  PracticeContext,
  PracticeMode,
  UserPreferences,
} from './types/api';

const PAGE_META: Record<AppRoute, { title: string; subtitle: string }> = {
  dashboard: { title: 'Dashboard', subtitle: 'Overview of your speech performance & practice momentum' },
  evaluate: { title: 'Speech Evaluation', subtitle: 'Record live audio or upload files for full speech analysis' },
  practice: { title: 'Practice Modes', subtitle: 'Interview, Presentation, and Daily Speaking exercises' },
  analytics: { title: 'Analytics', subtitle: 'Measured trends, weakness breakdown, and practice activity' },
  history: { title: 'Evaluation History', subtitle: 'Search, filter, compare, replay, and export evaluations' },
  learning: { title: 'Learning Progress', subtitle: 'Recurring weaknesses, drills, and personalized goals' },
  settings: { title: 'Settings', subtitle: 'Preferences, audio retention, and engine diagnostics' },
  results: { title: 'Evaluation Scorecard', subtitle: 'Measured speech metrics, acoustics, and coaching insights' },
};

const NAV_ITEMS: Array<{ id: AppRoute; label: string; icon: typeof LayoutDashboard; group: 'main' | 'insights' | 'system' }> = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, group: 'main' },
  { id: 'evaluate', label: 'Speech Evaluation', icon: Mic, group: 'main' },
  { id: 'practice', label: 'Practice Modes', icon: Compass, group: 'main' },
  { id: 'analytics', label: 'Analytics', icon: BarChart3, group: 'insights' },
  { id: 'history', label: 'Evaluation History', icon: History, group: 'insights' },
  { id: 'learning', label: 'Learning Progress', icon: TrendingUp, group: 'insights' },
  { id: 'settings', label: 'Settings', icon: Settings, group: 'system' },
];

export default function App() {
  const [authChecking, setAuthChecking] = useState(true);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [unauthScreen, setUnauthScreen] = useState<'landing' | 'auth'>('landing');
  const [authInitialMode, setAuthInitialMode] = useState<'login' | 'register'>('login');

  const [route, setRoute] = useState<AppRoute>('dashboard');
  const [previousRoute, setPreviousRoute] = useState<AppRoute>('dashboard');
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [activeResult, setActiveResult] = useState<EvaluationRecord | null>(null);
  const [practiceContext, setPracticeContext] = useState<PracticeContext | null>(null);
  const [practiceTab, setPracticeTab] = useState<'interview' | 'presentation' | 'daily'>('interview');

  const [prefs, setPrefs] = useState<UserPreferences | null>(null);
  const [apiStatus, setApiStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const [geminiReady, setGeminiReady] = useState<boolean>(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const notify = useCallback((type: 'success' | 'error' | 'info', message: string) => {
    const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, type, message }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const resetWorkspace = useCallback(() => {
    setActiveResult(null);
    setPracticeContext(null);
    setPrefs(null);
    setRoute('dashboard');
    setPreviousRoute('dashboard');
    setSidebarOpen(false);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      setAuthInitialMode('login');
      setUnauthScreen('auth');
      resetWorkspace();
      notify('info', 'Your session expired. Please sign in again.');
    });
    return () => setUnauthorizedHandler(null);
  }, [notify, resetWorkspace]);

  // Verify existing token + health on initial load
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const h = await api.health();
        if (alive) {
          setApiStatus(h.status === 'online' ? 'online' : 'offline');
          setGeminiReady(h.gemini_configured);
        }
      } catch {
        if (alive) setApiStatus('offline');
      }

      const token = getAuthToken();
      if (!token) {
        if (alive) setAuthChecking(false);
        return;
      }

      try {
        const me = await api.me();
        if (alive) setUser(me.user);
      } catch {
        setAuthToken(null);
        if (alive) setUser(null);
      } finally {
        if (alive) setAuthChecking(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  // Load user-specific preferences whenever authenticated user changes
  useEffect(() => {
    if (!user) return;
    let alive = true;
    (async () => {
      try {
        const s = await api.getSettings();
        if (alive) setPrefs(s.preferences);
      } catch {
        // handled cleanly via unauthorizedHandler or view error state
      }
    })();
    return () => {
      alive = false;
    };
  }, [user]);

  const handleAuthenticated = (auth: AuthResponse) => {
    setAuthToken(auth.accessToken);
    resetWorkspace();
    setUser(auth.user);
    notify(
      'success',
      auth.user.isDemo
        ? 'Entered isolated Demo Mode.'
        : `Welcome back, ${auth.user.fullName}.`
    );
  };

  const handleLogout = async (nextTarget: 'landing' | 'login' | 'register' = 'landing') => {
    try {
      if (getAuthToken()) {
        await api.logout();
      }
    } catch {
      // clear local token even if server session already expired
    }
    setAuthToken(null);
    if (nextTarget === 'landing') {
      setUnauthScreen('landing');
    } else {
      setAuthInitialMode(nextTarget);
      setUnauthScreen('auth');
    }
    setUser(null);
    resetWorkspace();
    notify('info', 'Signed out successfully.');
  };

  const navigate = (next: AppRoute) => {
    if (next !== 'results') setPreviousRoute(route === 'results' ? previousRoute : route);
    setRoute(next);
    setSidebarOpen(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const openReport = (record: EvaluationRecord) => {
    setPreviousRoute(route === 'results' ? previousRoute : route);
    setActiveResult(record);
    setRoute('results');
    setSidebarOpen(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const startMode = (mode: PracticeMode) => {
    if (mode === 'free_speech') {
      setPracticeContext(null);
      navigate('evaluate');
      return;
    }
    setPracticeTab(mode);
    navigate('practice');
  };

  const startPracticeSession = (ctx: PracticeContext) => {
    setPracticeContext(ctx);
    navigate('evaluate');
  };

  const handleEvaluationComplete = (record: EvaluationRecord) => {
    setActiveResult(record);
    setPracticeContext(null);
    setPreviousRoute('evaluate');
    setRoute('results');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  if (authChecking) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          background: 'var(--bg-base)',
          color: 'var(--text-secondary)',
          gap: 10,
        }}
      >
        <Loader2 size={18} className="spin" color="var(--teal)" />
        <span>Loading Orato AI...</span>
      </div>
    );
  }

  if (!user) {
    return (
      <>
        {unauthScreen === 'landing' ? (
          <LandingView
            onGetStarted={() => {
              setAuthInitialMode('register');
              setUnauthScreen('auth');
            }}
            onLogin={() => {
              setAuthInitialMode('login');
              setUnauthScreen('auth');
            }}
          />
        ) : (
          <AuthView
            key={authInitialMode}
            onAuthenticated={handleAuthenticated}
            onBackToLanding={() => setUnauthScreen('landing')}
            initialMode={authInitialMode}
          />
        )}
        <ToastStack toasts={toasts} onDismiss={dismissToast} />
      </>
    );
  }

  const meta = PAGE_META[route];

  return (
    <div className="app-shell">
      <div className={`sidebar-scrim ${sidebarOpen ? 'open' : ''}`} onClick={() => setSidebarOpen(false)} />

      {/* Sidebar Navigation */}
      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-brand" onClick={() => navigate('dashboard')}>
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

        <nav className="sidebar-nav" aria-label="Primary navigation">
          <div className="nav-section-label">Workspace</div>
          {NAV_ITEMS.filter((i) => i.group === 'main').map((item) => {
            const Icon = item.icon;
            const active = route === item.id || (route === 'results' && item.id === 'evaluate');
            return (
              <button
                key={item.id}
                className={`nav-item ${active ? 'active' : ''}`}
                onClick={() => {
                  if (item.id === 'evaluate') setPracticeContext(null);
                  navigate(item.id);
                }}
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </button>
            );
          })}

          <div className="nav-section-label">Intelligence</div>
          {NAV_ITEMS.filter((i) => i.group === 'insights').map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                className={`nav-item ${route === item.id ? 'active' : ''}`}
                onClick={() => navigate(item.id)}
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </button>
            );
          })}

          <div className="nav-section-label">System</div>
          {NAV_ITEMS.filter((i) => i.group === 'system').map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                className={`nav-item ${route === item.id ? 'active' : ''}`}
                onClick={() => navigate(item.id)}
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 2, paddingBottom: 8, borderBottom: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
              <span style={{ color: 'var(--text-primary)', fontWeight: 600, fontSize: '0.79rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {user.fullName}
              </span>
              {user.isDemo && <span className="badge badge-teal">Demo</span>}
            </div>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {user.email}
            </span>
          </div>

          <div className="status-line">
            <span className={`status-dot ${apiStatus === 'online' ? 'online' : apiStatus === 'offline' ? 'offline' : ''}`} />
            <span>
              {apiStatus === 'online' ? 'Backend Online' : apiStatus === 'offline' ? 'Backend Offline' : 'Connecting...'}
              {' · '}
              {geminiReady ? 'Gemini' : 'Fallback'}
            </span>
          </div>

          <button
            className="btn btn-secondary btn-sm"
            style={{ width: '100%', justifyContent: 'center', marginTop: 2 }}
            onClick={() => handleLogout('landing')}
          >
            <LogOut size={13} /> {user.isDemo ? 'Exit Demo' : 'Log Out'}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="main-area">
        {user.isDemo && (
          <div className="demo-strip">
            <span>
              <strong>Demo Mode</strong> &mdash; Isolated demo workspace. Deletions are disabled.
            </span>
            <div style={{ display: 'flex', gap: 8 }}>
              <button className="btn btn-secondary btn-sm" onClick={() => handleLogout('login')}>
                Sign In
              </button>
              <button className="btn btn-primary btn-sm" onClick={() => handleLogout('register')}>
                Create Account
              </button>
            </div>
          </div>
        )}

        <header className="topbar">
          <div className="topbar-left">
            <button
              className="btn btn-secondary btn-sm mobile-menu-btn"
              onClick={() => setSidebarOpen((v) => !v)}
              aria-label="Toggle navigation menu"
            >
              {sidebarOpen ? <X size={16} /> : <Menu size={16} />}
            </button>
            <div className="breadcrumb">
              <span className="breadcrumb-root">Orato AI</span>
              <span className="breadcrumb-sep">/</span>
              <span className="topbar-title">{meta.title}</span>
            </div>
          </div>

          <div className="topbar-right">
            <div className="topbar-coach-pill">
              <span className={`status-dot ${apiStatus === 'online' ? 'online' : apiStatus === 'offline' ? 'offline' : ''}`} />
              <span>
                {apiStatus === 'online'
                  ? geminiReady
                    ? 'Gemini Ready'
                    : 'Fallback Mode'
                  : apiStatus === 'offline'
                  ? 'Offline'
                  : 'Checking...'}
              </span>
            </div>
            <button
              className="btn btn-primary btn-sm"
              onClick={() => {
                setPracticeContext(null);
                navigate('evaluate');
              }}
            >
              <Plus size={14} /> Evaluate
            </button>
          </div>
        </header>

        <main className="page-content" key={user.id}>
          <Suspense
            fallback={
              <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                <div className="skeleton" style={{ height: 110 }} />
                <div className="skeleton" style={{ height: 240 }} />
              </div>
            }
          >
            {route === 'dashboard' && (
              <DashboardView
                onNavigate={navigate}
                onStartMode={startMode}
                onOpenReport={openReport}
              />
            )}

            {route === 'evaluate' && (
              <EvaluationView
                context={practiceContext}
                defaultLanguage={prefs?.defaultLanguage || 'auto'}
                defaultRetainAudio={prefs?.retainAudio ?? true}
                onClearContext={() => setPracticeContext(null)}
                onComplete={handleEvaluationComplete}
                onNotify={notify}
              />
            )}

            {route === 'practice' && (
              <PracticeView
                initialTab={practiceTab}
                defaultDailyDuration={prefs?.defaultDailyDurationSeconds || 60}
                onStartPractice={startPracticeSession}
              />
            )}

            {route === 'analytics' && (
              <AnalyticsView
                onStartEvaluation={() => navigate('evaluate')}
                onOpenReport={openReport}
              />
            )}

            {route === 'history' && (
              <HistoryView
                onOpenReport={openReport}
                onStartEvaluation={() => navigate('evaluate')}
                onNotify={notify}
              />
            )}

            {route === 'learning' && (
              <LearningView
                onStartMode={startMode}
                onNotify={notify}
              />
            )}

            {route === 'settings' && (
              <SettingsView
                onSaved={(nextPrefs) => setPrefs(nextPrefs)}
                onNotify={notify}
              />
            )}

            {route === 'results' && (
              <ResultsView
                record={activeResult}
                onNewEvaluation={() => {
                  setPracticeContext(null);
                  navigate('evaluate');
                }}
                onBack={() => navigate(previousRoute)}
              />
            )}
          </Suspense>
        </main>
      </div>

      <ToastStack toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
