import { useCallback, useEffect, useState } from 'react';
import {
  Target,
  TrendingUp,
  TrendingDown,
  Flame,
  Plus,
  CheckCircle2,
  Trash2,
  AlertCircle,
  ArrowRight,
  Compass,
} from 'lucide-react';
import { api, formatModeLabel } from '../lib/api';
import type { LearningProgress, PracticeMode } from '../types/api';

interface LearningViewProps {
  onStartMode: (mode: PracticeMode) => void;
  onNotify: (type: 'success' | 'error' | 'info', msg: string) => void;
}

export function LearningView({ onStartMode, onNotify }: LearningViewProps) {
  const [data, setData] = useState<LearningProgress | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [newTitle, setNewTitle] = useState('');
  const [newMetric, setNewMetric] = useState('fluency');
  const [newTarget, setNewTarget] = useState(85);
  const [savingGoal, setSavingGoal] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getLearningProgress();
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load learning progress.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreateGoal = async (payload?: {
    title: string;
    metric: string;
    target_value: number;
    baseline_value?: number | null;
    source?: 'user' | 'recommended';
  }) => {
    const body = payload || {
      title: newTitle.trim(),
      metric: newMetric,
      target_value: Number(newTarget),
      source: 'user' as const,
    };
    if (!body.title) return;
    setSavingGoal(true);
    try {
      await api.createGoal(body);
      onNotify('success', 'Practice goal saved.');
      if (!payload) setNewTitle('');
      load();
    } catch (err) {
      onNotify('error', err instanceof Error ? err.message : 'Could not save goal.');
    } finally {
      setSavingGoal(false);
    }
  };

  const handleGoalAction = async (id: string, action: 'achieved' | 'delete') => {
    try {
      if (action === 'delete') {
        await api.deleteGoal(id);
        onNotify('info', 'Goal removed.');
      } else {
        await api.updateGoalStatus(id, 'achieved');
        onNotify('success', 'Goal marked achieved!');
      }
      load();
    } catch (err) {
      onNotify('error', err instanceof Error ? err.message : 'Failed updating goal.');
    }
  };

  if (loading) {
    return (
      <div className="grid-2">
        {[1, 2, 3, 4].map((i) => <div key={i} className="skeleton" style={{ height: 170 }} />)}
      </div>
    );
  }

  if (error) {
    return (
      <div className="banner banner-error">
        <AlertCircle size={16} />
        <span>{error}</span>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="page-intro">
        <div>
          <h1>Learning Progress</h1>
          <p>Track recurring communication weaknesses, matched practice drills, and personal score targets.</p>
        </div>
      </div>

      {/* Unified Summary Strip */}
      <div className="metric-strip">
        <div className="metric-cell">
          <div className="metric-label">Current Streak <Flame size={13} color="var(--amber)" /></div>
          <div className="metric-value">{data.currentStreakDays}d</div>
          <div className="metric-sub">{data.dailyCompletedCount} daily drill(s) completed</div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Evaluations Analyzed</div>
          <div className="metric-value">{data.totalEvaluations}</div>
          <div className="metric-sub">Persisted history</div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Focus Areas</div>
          <div className="metric-value">{data.recurringWeaknesses.length}</div>
          <div className="metric-sub">Recurring patterns</div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Active Goals</div>
          <div className="metric-value">{data.goals.filter((g) => g.status === 'active').length}</div>
          <div className="metric-sub">{data.goals.filter((g) => g.status === 'achieved').length} achieved</div>
        </div>
      </div>

      {/* Recent vs Previous Comparisons */}
      {data.totalEvaluations > 0 && (
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Recent vs Previous Performance</h3>
              <p className="card-desc">{data.comparisonLabel}</p>
            </div>
          </div>
          <div className="grid-3">
            {data.metricComparisons.map((m) => (
              <div
                key={m.metric}
                style={{
                  padding: 14,
                  borderRadius: 10,
                  background: 'var(--bg-base)',
                  border: '1px solid var(--border)',
                }}
              >
                <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 6 }}>
                  {m.label}
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong style={{ fontSize: '1.35rem' }}>{m.recentAvg}</strong>
                  {m.delta !== null ? (
                    <span className={`badge ${m.delta >= 0 ? 'badge-teal' : 'badge-rose'}`}>
                      {m.delta >= 0 ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
                      {m.delta >= 0 ? `+${m.delta}` : m.delta}
                    </span>
                  ) : (
                    <span className="badge badge-neutral">Baseline</span>
                  )}
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', marginTop: 4 }}>
                  {m.previousAvg !== null ? `Previous avg: ${m.previousAvg}` : 'Record 1 more session to compare'}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Recurring Weaknesses + Targeted Exercises */}
      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Recurring Weaknesses</h3>
              <p className="card-desc">Derived strictly from your stored evaluations</p>
            </div>
          </div>
          {data.recurringWeaknesses.length === 0 ? (
            <div className="empty-state" style={{ padding: 28 }}>
              <div className="empty-icon"><Compass size={20} /></div>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.86rem' }}>
                No recurring weaknesses detected yet. Complete evaluations to surface patterns.
              </p>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {data.recurringWeaknesses.map((w) => (
                <div key={w.key}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', marginBottom: 4 }}>
                    <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{w.label}</span>
                    <span style={{ color: 'var(--text-muted)' }}>
                      {w.occurrences}x ({w.ratePercent}%)
                    </span>
                  </div>
                  <div className="bar-track">
                    <div className="bar-fill" style={{ width: `${Math.min(100, w.ratePercent)}%`, background: 'var(--teal)' }} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Targeted Exercise Plan</h3>
              <p className="card-desc">Recommended drills matched to your top weaknesses</p>
            </div>
          </div>
          {data.recommendedExercises.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.86rem' }}>
              Once evaluations flag recurring focus areas, targeted practice drills will appear here.
            </p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {data.recommendedExercises.map((ex) => (
                <div
                  key={ex.weaknessKey}
                  style={{
                    padding: 12,
                    borderRadius: 10,
                    background: 'var(--bg-base)',
                    border: '1px solid var(--border)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 6,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <strong style={{ fontSize: '0.9rem' }}>{ex.title}</strong>
                    <span className="badge badge-teal">{ex.duration}</span>
                  </div>
                  <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{ex.description}</p>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 2 }}>
                    <span className="badge badge-neutral">Targets: {ex.weaknessLabel}</span>
                    <button className="btn btn-secondary btn-sm" onClick={() => onStartMode(ex.mode)}>
                      Launch {formatModeLabel(ex.mode)} <ArrowRight size={12} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Personalized Goals */}
      <div className="grid-asymmetric">
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: 12 }}>Create Practice Goal</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div>
              <label className="field-label" htmlFor="goal-title">Goal Title</label>
              <input
                id="goal-title"
                className="input"
                placeholder="e.g., Cut fillers below 2 per talk"
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
              />
            </div>
            <div className="grid-2" style={{ gap: 10 }}>
              <div>
                <label className="field-label" htmlFor="goal-metric">Metric</label>
                <select id="goal-metric" className="select" value={newMetric} onChange={(e) => setNewMetric(e.target.value)}>
                  <option value="overall">Overall Score</option>
                  <option value="fluency">Fluency</option>
                  <option value="clarity">Clarity</option>
                  <option value="vocabulary">Vocabulary</option>
                  <option value="delivery">Delivery</option>
                  <option value="grammar">Grammar</option>
                  <option value="fillers">Max Fillers / Session</option>
                </select>
              </div>
              <div>
                <label className="field-label" htmlFor="goal-target">Target</label>
                <input
                  id="goal-target"
                  type="number"
                  min={0}
                  max={100}
                  className="input"
                  value={newTarget}
                  onChange={(e) => setNewTarget(Number(e.target.value))}
                />
              </div>
            </div>
            <button
              className="btn btn-primary"
              disabled={!newTitle.trim() || savingGoal}
              onClick={() => handleCreateGoal()}
            >
              <Plus size={14} /> Add Goal
            </button>
          </div>

          {data.suggestedGoals.length > 0 && (
            <div style={{ marginTop: 18, paddingTop: 14, borderTop: '1px solid var(--border)' }}>
              <div className="field-label">Suggested From Your Scores</div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {data.suggestedGoals.map((sg) => (
                  <div
                    key={sg.title}
                    style={{
                      padding: 10,
                      borderRadius: 8,
                      background: 'var(--bg-base)',
                      border: '1px solid var(--border)',
                    }}
                  >
                    <div style={{ fontWeight: 600, fontSize: '0.84rem', marginBottom: 3 }}>{sg.title}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 8 }}>{sg.reason}</div>
                    <button
                      className="btn btn-accent-outline btn-sm"
                      onClick={() =>
                        handleCreateGoal({
                          title: sg.title,
                          metric: sg.metric,
                          target_value: sg.targetValue,
                          baseline_value: sg.baselineValue,
                          source: 'recommended',
                        })
                      }
                    >
                      Adopt Goal
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Your Goals</h3>
              <p className="card-desc">Progress updates automatically from your latest 5 evaluations</p>
            </div>
            <Target size={16} color="var(--teal)" />
          </div>
          {data.goals.length === 0 ? (
            <div className="empty-state" style={{ padding: 28 }}>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.86rem' }}>
                No personal goals yet. Create a goal or adopt a data-backed suggestion on the left.
              </p>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {data.goals.map((g) => (
                <div
                  key={g.id}
                  style={{
                    padding: 14,
                    borderRadius: 10,
                    background: 'var(--bg-base)',
                    border: '1px solid var(--border)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 }}>
                    <div>
                      <strong style={{ fontSize: '0.92rem' }}>{g.title}</strong>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        Metric: {g.metric} · Target: {g.targetValue}
                        {g.currentValue !== null ? ` · Current avg: ${g.currentValue}` : ''}
                      </div>
                    </div>
                    <span className={`badge ${g.status === 'achieved' || g.achieved ? 'badge-teal' : 'badge-neutral'}`}>
                      {g.status === 'achieved' ? 'Achieved' : g.achieved ? 'Target Hit' : 'Active'}
                    </span>
                  </div>
                  <div className="bar-track">
                    <div
                      className="bar-fill"
                      style={{
                        width: `${g.progressPercent ?? 0}%`,
                        background: g.achieved || g.status === 'achieved' ? 'var(--emerald)' : 'var(--teal)',
                      }}
                    />
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
                    {g.status !== 'achieved' && (
                      <button className="btn btn-secondary btn-sm" onClick={() => handleGoalAction(g.id, 'achieved')}>
                        <CheckCircle2 size={13} /> Mark Achieved
                      </button>
                    )}
                    <button className="btn btn-danger btn-sm" onClick={() => handleGoalAction(g.id, 'delete')}>
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
