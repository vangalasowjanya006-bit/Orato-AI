import { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { BarChart3, AlertCircle, Mic } from 'lucide-react';
import { api, formatDuration, formatModeLabel, scoreTone } from '../lib/api';
import type { AnalyticsSummary, EvaluationRecord } from '../types/api';

interface AnalyticsViewProps {
  onStartEvaluation: () => void;
  onOpenReport: (record: EvaluationRecord) => void;
}

const TOOLTIP_STYLE = {
  backgroundColor: '#141417',
  border: '1px solid #32323B',
  borderRadius: '6px',
  color: '#F2F2F3',
  fontSize: '12px',
};

export function AnalyticsView({ onStartEvaluation, onOpenReport }: AnalyticsViewProps) {
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.getAnalytics();
        if (alive) setData(res);
      } catch (err) {
        if (alive) setError(err instanceof Error ? err.message : 'Unable to load analytics.');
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
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div className="grid-kpi">
          {[1, 2, 3, 4].map((i) => <div key={i} className="skeleton" style={{ height: 96 }} />)}
        </div>
        <div className="skeleton" style={{ height: 280 }} />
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

  if (!data || data.totalEvaluations === 0) {
    return (
      <div className="empty-state">
        <div className="empty-icon"><BarChart3 size={24} /></div>
        <h3 style={{ marginBottom: 6 }}>No analytics data yet</h3>
        <p style={{ color: 'var(--text-secondary)', maxWidth: 440, margin: '0 auto 18px' }}>
          All charts reflect real database evaluations only. Complete your first speech recording to populate trends and weakness insights.
        </p>
        <button className="btn btn-primary" onClick={onStartEvaluation}>
          <Mic size={15} /> Start First Evaluation
        </button>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="page-intro">
        <div>
          <h1>Analytics</h1>
          <p>Chronological trends across all persisted evaluations, weakness counts, and practice frequency.</p>
        </div>
      </div>

      {/* Unified KPI Strip */}
      <div className="metric-strip">
        <div className="metric-cell">
          <div className="metric-label">Total Evaluations</div>
          <div className="metric-value">{data.totalEvaluations}</div>
          <div className="metric-sub">Time: {formatDuration(data.totalSpeakingSeconds)}</div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Avg Overall</div>
          <div className="metric-value" style={{ color: scoreTone(data.avgOverall) }}>{data.avgOverall}</div>
          <div className="metric-sub">Best: {data.bestScore}/100</div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Fluency / Clarity</div>
          <div className="metric-value" style={{ fontSize: '1.35rem' }}>
            {data.avgFluency} <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>/</span> {data.avgClarity}
          </div>
          <div className="metric-sub">Pace: {data.avgWpm} WPM</div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Vocab / Delivery</div>
          <div className="metric-value" style={{ fontSize: '1.35rem' }}>
            {data.avgVocabulary} <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>/</span> {data.avgDelivery}
          </div>
          <div className="metric-sub">Fillers: {data.avgFillers} / session</div>
        </div>
      </div>

      {/* Overall Score Trend */}
      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Overall Score Progression</h3>
            <p className="card-desc">Latest {data.trends.length} session(s) in chronological order</p>
          </div>
        </div>
        <div style={{ width: '100%', height: 245 }}>
          <ResponsiveContainer>
            <AreaChart data={data.trends}>
              <CartesianGrid vertical={false} stroke="#24242A" />
              <XAxis dataKey="label" stroke="#6E6E78" tickLine={false} axisLine={{ stroke: '#24242A' }} fontSize={11} />
              <YAxis domain={[0, 100]} stroke="#6E6E78" tickLine={false} axisLine={false} fontSize={11} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Area
                type="monotone"
                dataKey="overall"
                name="Overall Score"
                stroke="#6475D9"
                strokeWidth={2}
                fill="#6475D9"
                fillOpacity={0.11}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Individual Metric Trends */}
      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Five-Pillar Trends</h3>
            <p className="card-desc">Fluency, Clarity, Vocabulary, Delivery, and Grammar over time</p>
          </div>
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
            {[
              ['Fluency', '#6475D9'],
              ['Clarity', '#97A4F2'],
              ['Vocabulary', '#8C8C98'],
              ['Delivery', '#414D91'],
              ['Grammar', '#C4C4CC'],
            ].map(([label, color]) => (
              <span key={label} style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                <span style={{ width: 9, height: 2, background: color }} /> {label}
              </span>
            ))}
          </div>
        </div>
        <div style={{ width: '100%', height: 255 }}>
          <ResponsiveContainer>
            <LineChart data={data.trends}>
              <CartesianGrid vertical={false} stroke="#24242A" />
              <XAxis dataKey="label" stroke="#6E6E78" tickLine={false} axisLine={{ stroke: '#24242A' }} fontSize={11} />
              <YAxis domain={[0, 100]} stroke="#6E6E78" tickLine={false} axisLine={false} fontSize={11} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Line type="monotone" dataKey="fluency" name="Fluency" stroke="#6475D9" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="clarity" name="Clarity" stroke="#97A4F2" strokeWidth={1.8} dot={false} />
              <Line type="monotone" dataKey="vocabulary" name="Vocabulary" stroke="#8C8C98" strokeWidth={1.6} dot={false} />
              <Line type="monotone" dataKey="delivery" name="Delivery" stroke="#414D91" strokeWidth={1.8} dot={false} />
              <Line type="monotone" dataKey="grammar" name="Grammar" stroke="#C4C4CC" strokeWidth={1.6} strokeDasharray="4 3" dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Weakness Distribution + Practice Activity */}
      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Weakness Distribution</h3>
              <p className="card-desc">Frequency of recurring communication issues</p>
            </div>
          </div>
          {data.weaknessDistribution.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>
              No recurring weaknesses flagged across your saved evaluations.
            </p>
          ) : (
            <div style={{ width: '100%', height: 240 }}>
              <ResponsiveContainer>
                <BarChart data={data.weaknessDistribution} layout="vertical" margin={{ left: 16 }}>
                  <CartesianGrid horizontal={false} stroke="#24242A" />
                  <XAxis type="number" allowDecimals={false} stroke="#6E6E78" tickLine={false} axisLine={{ stroke: '#24242A' }} fontSize={11} />
                  <YAxis type="category" dataKey="label" width={120} stroke="#A0A0AA" tickLine={false} axisLine={false} fontSize={11} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Bar dataKey="count" name="Occurrences" fill="#6475D9" radius={[0, 3, 3, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Practice Activity (Last 30 Days)</h3>
              <p className="card-desc">Sessions recorded per day</p>
            </div>
          </div>
          <div style={{ width: '100%', height: 240 }}>
            <ResponsiveContainer>
              <BarChart data={data.activityHistory}>
                <CartesianGrid vertical={false} stroke="#24242A" />
                <XAxis dataKey="label" stroke="#6E6E78" tickLine={false} axisLine={{ stroke: '#24242A' }} fontSize={10} interval={4} />
                <YAxis allowDecimals={false} stroke="#6E6E78" tickLine={false} axisLine={false} fontSize={11} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="sessions" name="Sessions" fill="#6475D9" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Mode Breakdown + Recent Table */}
      <div className="grid-asymmetric">
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: 14 }}>Sessions by Practice Mode</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {data.modeBreakdown.map((m) => (
              <div key={m.mode}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem', marginBottom: 4 }}>
                  <span>{m.label}</span>
                  <strong>{m.count}</strong>
                </div>
                <div className="bar-track">
                  <div
                    className="bar-fill"
                    style={{
                      width: `${Math.round((m.count / Math.max(1, data.totalEvaluations)) * 100)}%`,
                      background: 'var(--teal)',
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card">
          <h3 className="card-title" style={{ marginBottom: 12 }}>Recent Evaluations</h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Mode</th>
                  <th>Overall</th>
                  <th>Pace</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {data.recentEvaluations.map((r) => (
                  <tr key={r.id}>
                    <td>{r.date}</td>
                    <td><span className="badge badge-neutral">{formatModeLabel(r.practiceMode)}</span></td>
                    <td><strong style={{ color: scoreTone(r.scores.overall) }}>{r.scores.overall}</strong></td>
                    <td>{r.wpm} WPM</td>
                    <td>
                      <button className="btn btn-secondary btn-sm" onClick={() => onOpenReport(r)}>
                        Open
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
