import { useEffect, useState } from 'react';
import {
  Mic,
  Briefcase,
  Presentation,
  CalendarCheck,
  ArrowRight,
  ChevronRight,
  AlertCircle,
  Flame,
} from 'lucide-react';
import { api, formatDuration, formatModeLabel, scoreTone } from '../lib/api';
import type { AnalyticsSummary, AppRoute, EvaluationRecord, LearningProgress, PracticeMode } from '../types/api';

interface DashboardViewProps {
  onNavigate: (route: AppRoute) => void;
  onStartMode: (mode: PracticeMode) => void;
  onOpenReport: (record: EvaluationRecord) => void;
}

export function DashboardView({ onNavigate, onStartMode, onOpenReport }: DashboardViewProps) {
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [learning, setLearning] = useState<LearningProgress | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const [a, l] = await Promise.all([api.getAnalytics(), api.getLearningProgress()]);
        if (alive) {
          setAnalytics(a);
          setLearning(l);
        }
      } catch (err) {
        if (alive) setError(err instanceof Error ? err.message : 'Unable to load dashboard metrics.');
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  if (loading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div className="skeleton" style={{ height: 64 }} />
        <div className="skeleton" style={{ height: 92 }} />
        <div className="grid-dash">
          <div className="skeleton" style={{ height: 290 }} />
          <div className="skeleton" style={{ height: 290 }} />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="banner banner-error">
        <AlertCircle size={18} />
        <div>
          <strong>Dashboard unavailable:</strong> {error}
        </div>
      </div>
    );
  }

  const hasData = (analytics?.totalEvaluations || 0) > 0;
  const recent = (analytics?.recentEvaluations || []).slice(0, 6);

  const pillars = [
    { label: 'Fluency', weight: '22%', val: analytics?.avgFluency || 0 },
    { label: 'Clarity', weight: '22%', val: analytics?.avgClarity || 0 },
    { label: 'Vocabulary', weight: '16%', val: analytics?.avgVocabulary || 0 },
    { label: 'Delivery', weight: '22%', val: analytics?.avgDelivery || 0 },
    { label: 'Grammar', weight: '18%', val: analytics?.avgGrammar || 0 },
  ];

  const modes: Array<{ id: PracticeMode; label: string; desc: string; icon: typeof Mic }> = [
    { id: 'free_speech', label: 'Free Speech Analysis', desc: 'Open recording or file upload', icon: Mic },
    { id: 'interview', label: 'Interview Practice', desc: 'HR, Technical & General prompts', icon: Briefcase },
    { id: 'presentation', label: 'Presentation Practice', desc: 'Structured topics & target timing', icon: Presentation },
    { id: 'daily', label: 'Daily Speaking', desc: 'Short prompts tied to focus areas', icon: CalendarCheck },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
      {/* Editorial Intro Header */}
      <div className="page-intro">
        <div>
          <h1>Speaking Workspace</h1>
          <p>Review measured communication performance, launch practice sessions, and track steady improvement.</p>
        </div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <button className="btn btn-primary" onClick={() => onNavigate('evaluate')}>
            <Mic size={15} /> Start Evaluation
          </button>
          <button className="btn btn-secondary" onClick={() => onNavigate('practice')}>
            Practice Studio <ArrowRight size={14} />
          </button>
        </div>
      </div>

      {/* Unified Hairline-Divided Metric Strip */}
      <div className="metric-strip">
        <div className="metric-cell">
          <div className="metric-label">Evaluations</div>
          <div className="metric-value">{analytics?.totalEvaluations ?? 0}</div>
          <div className="metric-sub">{hasData ? `Latest ${analytics?.latestScore}/100` : 'No sessions yet'}</div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Average Score</div>
          <div className="metric-value" style={{ color: hasData ? scoreTone(analytics?.avgOverall || 0) : undefined }}>
            {hasData ? analytics?.avgOverall : '—'}
          </div>
          <div className="metric-sub">
            {analytics?.scoreDelta !== null && analytics?.scoreDelta !== undefined
              ? `${analytics.scoreDelta >= 0 ? '+' : ''}${analytics.scoreDelta} vs previous`
              : 'Out of 100'}
          </div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Best Score</div>
          <div className="metric-value">{hasData ? analytics?.bestScore : '—'}</div>
          <div className="metric-sub">{hasData ? `${analytics?.avgWpm} WPM avg` : 'Record first clip'}</div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Practice Time</div>
          <div className="metric-value">{formatDuration(analytics?.totalSpeakingSeconds || 0)}</div>
          <div className="metric-sub">
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
              <Flame size={12} color="var(--amber)" /> {learning?.currentStreakDays || 0}-day streak
            </span>
          </div>
        </div>
      </div>

      {/* Main Asymmetric Split: Recent Sessions Table + Pillar & Modes Rail */}
      <div className="grid-dash">
        <div className="card" style={{ padding: 0, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '16px 20px', borderBottom: '1px solid var(--border)' }}>
            <div>
              <h2 className="card-title">Recent Evaluations</h2>
              <p className="card-desc">Select any session row to open its full scorecard</p>
            </div>
            {hasData && (
              <button className="btn btn-ghost btn-sm" onClick={() => onNavigate('history')}>
                All History <ArrowRight size={13} />
              </button>
            )}
          </div>

          {hasData ? (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Session</th>
                    <th>Mode</th>
                    <th>Pace</th>
                    <th style={{ textAlign: 'right' }}>Score</th>
                  </tr>
                </thead>
                <tbody>
                  {recent.map((item) => (
                    <tr key={item.id} className="clickable" onClick={() => onOpenReport(item)}>
                      <td style={{ maxWidth: 320 }}>
                        <div style={{ color: 'var(--text-primary)', fontWeight: 500, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {item.topic || item.transcript}
                        </div>
                        <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: 2 }}>
                          {item.date} · {formatDuration(item.duration)}
                        </div>
                      </td>
                      <td>
                        <span className="badge badge-neutral">{formatModeLabel(item.practiceMode)}</span>
                      </td>
                      <td className="tabular" style={{ whiteSpace: 'nowrap' }}>{item.wpm} WPM</td>
                      <td className="tabular" style={{ textAlign: 'right' }}>
                        <strong style={{ fontSize: '0.96rem', color: scoreTone(item.scores.overall) }}>
                          {item.scores.overall}
                        </strong>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div style={{ padding: '44px 24px', textAlign: 'center' }}>
              <div className="empty-icon"><Mic size={20} /></div>
              <h3 style={{ fontSize: '0.98rem', marginBottom: 6 }}>No evaluations recorded yet</h3>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.84rem', maxWidth: 380, margin: '0 auto 16px' }}>
                Record or upload your first clip to populate metrics, trends, and coaching recommendations.
              </p>
              <button className="btn btn-primary btn-sm" onClick={() => onNavigate('evaluate')}>
                Record First Speech
              </button>
            </div>
          )}
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          {/* Five-Pillar Snapshot */}
          <div className="card">
            <div className="card-header" style={{ marginBottom: 14 }}>
              <div>
                <h2 className="card-title">Five-Pillar Averages</h2>
                <p className="card-desc">
                  {hasData ? `Across ${analytics?.totalEvaluations} evaluation(s)` : 'Populates after first evaluation'}
                </p>
              </div>
              <button className="btn btn-ghost btn-sm" onClick={() => onNavigate('analytics')}>
                Trends
              </button>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {pillars.map((m) => (
                <div key={m.label}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', fontSize: '0.8rem', marginBottom: 5 }}>
                    <span style={{ color: 'var(--text-secondary)' }}>
                      {m.label} <span style={{ color: 'var(--text-muted)', fontSize: '0.7rem' }}>{m.weight}</span>
                    </span>
                    <strong className="tabular" style={{ color: hasData ? scoreTone(m.val) : 'var(--text-muted)' }}>
                      {hasData ? m.val : '—'}
                    </strong>
                  </div>
                  <div className="bar-track">
                    <div
                      className="bar-fill"
                      style={{ width: hasData ? `${Math.min(100, m.val)}%` : '0%', background: 'var(--teal)' }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Quick Practice List */}
          <div className="card" style={{ padding: '16px 18px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
              <h2 className="card-title">Quick Start</h2>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>4 modes</span>
            </div>
            <div className="list-rows">
              {modes.map((m) => {
                const Icon = m.icon;
                return (
                  <button
                    key={m.id}
                    className="list-row-btn"
                    onClick={() => (m.id === 'free_speech' ? onNavigate('evaluate') : onStartMode(m.id))}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 11, minWidth: 0 }}>
                      <Icon size={16} color="var(--teal-light)" style={{ flexShrink: 0 }} />
                      <div style={{ minWidth: 0 }}>
                        <div style={{ color: 'var(--text-primary)', fontWeight: 500, fontSize: '0.84rem' }}>{m.label}</div>
                        <div style={{ color: 'var(--text-muted)', fontSize: '0.73rem' }}>{m.desc}</div>
                      </div>
                    </div>
                    <ChevronRight size={14} color="var(--text-muted)" />
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
