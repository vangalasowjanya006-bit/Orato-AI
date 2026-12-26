import { useEffect, useState } from 'react';
import { Save, ShieldCheck, Server, AlertCircle, CheckCircle2 } from 'lucide-react';
import { api } from '../lib/api';
import type { SystemStatus, UserPreferences } from '../types/api';

interface SettingsViewProps {
  onSaved: (prefs: UserPreferences) => void;
  onNotify: (type: 'success' | 'error' | 'info', msg: string) => void;
}

export function SettingsView({ onSaved, onNotify }: SettingsViewProps) {
  const [prefs, setPrefs] = useState<UserPreferences | null>(null);
  const [system, setSystem] = useState<SystemStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.getSettings();
        if (alive) {
          setPrefs(res.preferences);
          setSystem(res.system);
        }
      } catch (err) {
        if (alive) setError(err instanceof Error ? err.message : 'Unable to load settings.');
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prefs) return;
    setSaving(true);
    try {
      const res = await api.updateSettings(prefs);
      setPrefs(res.preferences);
      onSaved(res.preferences);
      onNotify('success', 'Preferences saved to database.');
    } catch (err) {
      onNotify('error', err instanceof Error ? err.message : 'Failed saving settings.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="skeleton" style={{ height: 320 }} />;
  }

  if (error || !prefs) {
    return (
      <div className="banner banner-error">
        <AlertCircle size={16} />
        <span>{error || 'Settings could not be loaded.'}</span>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="page-intro">
        <div>
          <h1>Settings</h1>
          <p>Manage default language, audio retention, target benchmarks, and inspect live engine diagnostics.</p>
        </div>
      </div>
      <div className="grid-asymmetric">
      <form className="card" onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div className="card-header" style={{ marginBottom: 4 }}>
          <div>
            <h3 className="card-title">Workspace Preferences</h3>
            <p className="card-desc">Defaults applied across evaluations and practice modes.</p>
          </div>
          <ShieldCheck size={18} color="var(--teal)" />
        </div>

        <div>
          <label className="field-label" htmlFor="set-name">Display Name</label>
          <input
            id="set-name"
            className="input"
            value={prefs.displayName}
            onChange={(e) => setPrefs({ ...prefs, displayName: e.target.value })}
          />
        </div>

        <div className="grid-2" style={{ gap: 12 }}>
          <div>
            <label className="field-label" htmlFor="set-lang">Default Language</label>
            <select
              id="set-lang"
              className="select"
              value={prefs.defaultLanguage}
              onChange={(e) => setPrefs({ ...prefs, defaultLanguage: e.target.value })}
            >
              <option value="auto">Auto Detect (Multilingual)</option>
              <option value="english">English</option>
              <option value="telugu">Telugu (తెలుగు)</option>
              <option value="hindi">Hindi (हिन्दी)</option>
              <option value="tamil">Tamil (தமிழ்)</option>
              <option value="kannada">Kannada (ಕನ್ನಡ)</option>
            </select>
          </div>
          <div>
            <label className="field-label" htmlFor="set-daily">Default Daily Duration</label>
            <select
              id="set-daily"
              className="select"
              value={prefs.defaultDailyDurationSeconds}
              onChange={(e) => setPrefs({ ...prefs, defaultDailyDurationSeconds: Number(e.target.value) })}
            >
              <option value={30}>30 seconds</option>
              <option value={45}>45 seconds</option>
              <option value={60}>60 seconds</option>
              <option value={90}>90 seconds</option>
              <option value={120}>120 seconds</option>
            </select>
          </div>
        </div>

        <div className="grid-3" style={{ gap: 12 }}>
          <div>
            <label className="field-label" htmlFor="set-score">Target Score</label>
            <input
              id="set-score"
              type="number"
              min={40}
              max={100}
              className="input"
              value={prefs.targetOverallScore}
              onChange={(e) => setPrefs({ ...prefs, targetOverallScore: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="field-label" htmlFor="set-wpm-min">Min WPM</label>
            <input
              id="set-wpm-min"
              type="number"
              min={60}
              max={180}
              className="input"
              value={prefs.targetWpmMin}
              onChange={(e) => setPrefs({ ...prefs, targetWpmMin: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="field-label" htmlFor="set-wpm-max">Max WPM</label>
            <input
              id="set-wpm-max"
              type="number"
              min={100}
              max={240}
              className="input"
              value={prefs.targetWpmMax}
              onChange={(e) => setPrefs({ ...prefs, targetWpmMax: Number(e.target.value) })}
            />
          </div>
        </div>

        <label
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            padding: 12,
            borderRadius: 10,
            border: '1px solid var(--border)',
            background: 'var(--bg-base)',
            cursor: 'pointer',
          }}
        >
          <input
            type="checkbox"
            checked={prefs.retainAudio}
            onChange={(e) => setPrefs({ ...prefs, retainAudio: e.target.checked })}
          />
          <div>
            <div style={{ fontWeight: 600, fontSize: '0.86rem' }}>Retain audio recordings for playback</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              When disabled, uploaded audio files are removed right after analysis while scores &amp; transcripts remain.
            </div>
          </div>
        </label>

        <div>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            <Save size={15} /> {saving ? 'Saving...' : 'Save Preferences'}
          </button>
        </div>
      </form>

      {/* Engine & System Diagnostics */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        {system && (
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">System &amp; AI Engine Status</h3>
                <p className="card-desc">Live configuration reported by FastAPI backend</p>
              </div>
              <Server size={18} color="var(--teal)" />
            </div>
            <div className="list-rows" style={{ fontSize: '0.82rem' }}>
              <div className="list-row">
                <span style={{ color: 'var(--text-muted)' }}>Version</span>
                <strong>v{system.version} ({system.environment})</strong>
              </div>
              <div className="list-row">
                <span style={{ color: 'var(--text-muted)' }}>Database Backend</span>
                <span className="badge badge-teal">{system.databaseBackend}</span>
              </div>
              <div className="list-row">
                <span style={{ color: 'var(--text-muted)' }}>Whisper Model</span>
                <strong>{system.whisperModel}</strong>
              </div>
              <div className="list-row">
                <span style={{ color: 'var(--text-muted)' }}>Gemini Coaching API</span>
                {system.geminiConfigured ? (
                  <span className="badge badge-teal">
                    <CheckCircle2 size={11} /> Configured ({system.geminiModel})
                  </span>
                ) : (
                  <span className="badge badge-amber">Fallback Mode (No Key)</span>
                )}
              </div>
              <div className="list-row">
                <span style={{ color: 'var(--text-muted)' }}>Max Upload Size</span>
                <strong>{system.maxUploadMb} MB</strong>
              </div>
            </div>
          </div>
        )}

        {system && (
          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 10 }}>Configured Scoring Weights</h3>
            <p style={{ color: 'var(--text-muted)', fontSize: '0.78rem', marginBottom: 12 }}>
              Adjustable server-side via environment variables (`WEIGHT_FLUENCY`, `WEIGHT_CLARITY`, etc.).
            </p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 9 }}>
              {Object.entries(system.scoringWeights).map(([k, v]) => (
                <div key={k}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', marginBottom: 3 }}>
                    <span style={{ textTransform: 'capitalize' }}>{k}</span>
                    <strong>{Math.round(v * 100)}%</strong>
                  </div>
                  <div className="bar-track">
                    <div className="bar-fill" style={{ width: `${Math.round(v * 100)}%`, background: 'var(--teal)' }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
    </div>
  );
}
