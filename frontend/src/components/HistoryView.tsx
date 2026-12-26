import { useCallback, useEffect, useState } from 'react';
import {
  Search,
  Trash2,
  Download,
  Eye,
  GitCompare,
  History,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  X,
} from 'lucide-react';
import { api, formatDuration, formatModeLabel, scoreTone } from '../lib/api';
import { AuthAudio } from './ui/AuthAudio';
import { ConfirmModal } from './ui/ConfirmModal';
import type { CompareResponse, EvaluationRecord } from '../types/api';

interface HistoryViewProps {
  onOpenReport: (record: EvaluationRecord) => void;
  onStartEvaluation: () => void;
  onNotify: (type: 'success' | 'error' | 'info', msg: string) => void;
}

export function HistoryView({ onOpenReport, onStartEvaluation, onNotify }: HistoryViewProps) {
  const [items, setItems] = useState<EvaluationRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [practiceMode, setPracticeMode] = useState('all');
  const [sortBy, setSortBy] = useState('newest');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const [deleteTarget, setDeleteTarget] = useState<EvaluationRecord | null>(null);
  const [deleting, setDeleting] = useState(false);

  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [compareData, setCompareData] = useState<CompareResponse | null>(null);
  const [comparing, setComparing] = useState(false);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getHistoryPaged({
        search: search.trim() || undefined,
        practiceMode,
        dateFrom: dateFrom || undefined,
        dateTo: dateTo || undefined,
        sortBy,
        page,
        pageSize: 10,
      });
      setItems(res.items);
      setTotal(res.total);
      setTotalPages(res.totalPages);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load evaluation history.');
    } finally {
      setLoading(false);
    }
  }, [search, practiceMode, dateFrom, dateTo, sortBy, page]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      loadHistory();
    }, 180);
    return () => window.clearTimeout(t);
  }, [loadHistory]);

  const toggleCompare = (id: string) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 2) return [prev[1], id];
      return [...prev, id];
    });
  };

  const runCompare = async () => {
    if (compareIds.length !== 2) return;
    setComparing(true);
    try {
      const res = await api.compareEvaluations(compareIds[0], compareIds[1]);
      setCompareData(res);
    } catch (err) {
      onNotify('error', err instanceof Error ? err.message : 'Comparison failed.');
    } finally {
      setComparing(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteEvaluation(deleteTarget.id);
      onNotify('success', 'Evaluation and any retained audio removed.');
      setCompareIds((prev) => prev.filter((id) => id !== deleteTarget.id));
      setDeleteTarget(null);
      loadHistory();
    } catch (err) {
      onNotify('error', err instanceof Error ? err.message : 'Failed to delete evaluation.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="page-intro">
        <div>
          <h1>Evaluation History</h1>
          <p>Search, filter, compare two sessions side by side, replay retained audio, or export PDF reports.</p>
        </div>
        {compareIds.length > 0 && (
          <button
            className="btn btn-accent-outline btn-sm"
            disabled={compareIds.length !== 2 || comparing}
            onClick={runCompare}
          >
            <GitCompare size={13} />
            {compareIds.length === 2 ? 'Compare Selected (2)' : 'Select 1 more'}
          </button>
        )}
      </div>

      {/* Filters Bar */}
      <div className="card" style={{ padding: 14 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: 12 }}>
          <div style={{ gridColumn: 'span 1', position: 'relative' }}>
            <label className="field-label" htmlFor="hist-search">Search Transcript / Topic</label>
            <div style={{ position: 'relative' }}>
              <Search size={14} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
              <input
                id="hist-search"
                className="input"
                style={{ paddingLeft: 32 }}
                placeholder="Keywords..."
                value={search}
                onChange={(e) => { setPage(1); setSearch(e.target.value); }}
              />
            </div>
          </div>
          <div>
            <label className="field-label" htmlFor="hist-mode">Practice Mode</label>
            <select
              id="hist-mode"
              className="select"
              value={practiceMode}
              onChange={(e) => { setPage(1); setPracticeMode(e.target.value); }}
            >
              <option value="all">All Modes</option>
              <option value="free_speech">Free Speech</option>
              <option value="interview">Interview</option>
              <option value="presentation">Presentation</option>
              <option value="daily">Daily Practice</option>
            </select>
          </div>
          <div>
            <label className="field-label" htmlFor="hist-sort">Sort Order</label>
            <select
              id="hist-sort"
              className="select"
              value={sortBy}
              onChange={(e) => { setPage(1); setSortBy(e.target.value); }}
            >
              <option value="newest">Newest First</option>
              <option value="oldest">Oldest First</option>
              <option value="highest_score">Highest Score</option>
              <option value="lowest_score">Lowest Score</option>
              <option value="longest">Longest Duration</option>
            </select>
          </div>
          <div>
            <label className="field-label" htmlFor="hist-from">From Date</label>
            <input
              id="hist-from"
              type="date"
              className="input"
              value={dateFrom}
              onChange={(e) => { setPage(1); setDateFrom(e.target.value); }}
            />
          </div>
          <div>
            <label className="field-label" htmlFor="hist-to">To Date</label>
            <input
              id="hist-to"
              type="date"
              className="input"
              value={dateTo}
              onChange={(e) => { setPage(1); setDateTo(e.target.value); }}
            />
          </div>
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12, flexWrap: 'wrap', gap: 10 }}>
          <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
            Showing <strong>{items.length}</strong> of <strong>{total}</strong> evaluation(s)
          </span>
          <div style={{ display: 'flex', gap: 8 }}>
            {compareIds.length > 0 && (
              <button
                className="btn btn-accent-outline btn-sm"
                disabled={compareIds.length !== 2 || comparing}
                onClick={runCompare}
              >
                <GitCompare size={13} />
                {compareIds.length === 2 ? 'Compare Selected (2)' : 'Select 1 more to compare'}
              </button>
            )}
            {(search || practiceMode !== 'all' || dateFrom || dateTo) && (
              <button
                className="btn btn-ghost btn-sm"
                onClick={() => {
                  setSearch('');
                  setPracticeMode('all');
                  setDateFrom('');
                  setDateTo('');
                  setPage(1);
                }}
              >
                Reset Filters
              </button>
            )}
          </div>
        </div>
      </div>

      {error && (
        <div className="banner banner-error">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {[1, 2, 3].map((i) => <div key={i} className="skeleton" style={{ height: 96 }} />)}
        </div>
      ) : items.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon"><History size={22} /></div>
          <h3 style={{ marginBottom: 6 }}>
            {total === 0 ? 'No evaluations yet' : 'No matching evaluations found'}
          </h3>
          <p style={{ color: 'var(--text-secondary)', marginBottom: 16 }}>
            {total === 0
              ? 'Record your first speech to start building your evaluation history.'
              : 'Try broadening your search keywords or clearing date filters.'}
          </p>
          <button className="btn btn-primary" onClick={onStartEvaluation}>
            New Speech Evaluation
          </button>
        </div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th style={{ width: 38 }}>Cmp</th>
                  <th>Session / Transcript</th>
                  <th>Mode</th>
                  <th>Language</th>
                  <th>Duration</th>
                  <th>Pace</th>
                  <th style={{ textAlign: 'right' }}>Score</th>
                  <th style={{ textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => {
                  const selected = compareIds.includes(item.id);
                  return (
                    <tr
                      key={item.id}
                      style={{ background: selected ? 'var(--teal-soft)' : undefined }}
                    >
                      <td>
                        <button
                          className={`btn btn-sm ${selected ? 'btn-accent-outline' : 'btn-ghost'}`}
                          style={{ padding: 4 }}
                          onClick={() => toggleCompare(item.id)}
                          title="Select for comparison"
                        >
                          <GitCompare size={13} />
                        </button>
                      </td>
                      <td style={{ maxWidth: 320 }}>
                        <div style={{ color: 'var(--text-primary)', fontWeight: 500, fontSize: '0.83rem' }}>
                          {item.topic || 'Speech Evaluation'}
                        </div>
                        <div
                          style={{
                            color: 'var(--text-muted)',
                            fontSize: '0.75rem',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                            maxWidth: 300,
                            marginTop: 2,
                          }}
                        >
                          {item.transcript}
                        </div>
                        <div style={{ color: 'var(--text-muted)', fontSize: '0.7rem', marginTop: 2 }}>{item.date}</div>
                        {item.audioAvailable && item.audioUrl && (
                          <div style={{ marginTop: 6, maxWidth: 260 }}>
                            <AuthAudio evalId={item.id} style={{ height: 28 }} />
                          </div>
                        )}
                      </td>
                      <td><span className="badge badge-neutral">{formatModeLabel(item.practiceMode)}</span></td>
                      <td style={{ whiteSpace: 'nowrap', fontSize: '0.76rem' }}>{item.language}</td>
                      <td className="tabular" style={{ whiteSpace: 'nowrap' }}>{formatDuration(item.duration)}</td>
                      <td className="tabular" style={{ whiteSpace: 'nowrap' }}>{item.wpm} WPM</td>
                      <td className="tabular" style={{ textAlign: 'right' }}>
                        <strong style={{ fontSize: '0.98rem', color: scoreTone(item.scores.overall) }}>
                          {item.scores.overall}
                        </strong>
                      </td>
                      <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                        <div style={{ display: 'inline-flex', gap: 5 }}>
                          <button
                            className="btn btn-secondary btn-sm"
                            onClick={() => onOpenReport(item)}
                            title="View full report"
                          >
                            <Eye size={13} />
                          </button>
                          <button
                            className="btn btn-secondary btn-sm"
                            onClick={() => {
                              api.downloadReportPdf(item.id).catch((err) => {
                                onNotify('error', err instanceof Error ? err.message : 'Unable to export PDF report.');
                              });
                            }}
                            title="Download PDF"
                          >
                            <Download size={13} />
                          </button>
                          <button
                            className="btn btn-danger btn-sm"
                            onClick={() => setDeleteTarget(item)}
                            title="Delete evaluation"
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 12 }}>
          <button className="btn btn-secondary btn-sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            <ChevronLeft size={14} /> Prev
          </button>
          <span style={{ fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
            Page {page} of {totalPages}
          </span>
          <button className="btn btn-secondary btn-sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
            Next <ChevronRight size={14} />
          </button>
        </div>
      )}

      {/* Side-by-Side Comparison Modal */}
      {compareData && (
        <div className="modal-backdrop" onClick={() => setCompareData(null)}>
          <div className="modal-card" style={{ maxWidth: 680 }} onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
              <h3>Evaluation Comparison</h3>
              <button className="btn btn-ghost btn-sm" onClick={() => setCompareData(null)}>
                <X size={16} />
              </button>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Base ({compareData.base.date})</th>
                    <th>Target ({compareData.target.date})</th>
                    <th>Change</th>
                  </tr>
                </thead>
                <tbody>
                  {['overall', 'fluency', 'clarity', 'vocabulary', 'delivery', 'grammar', 'wpm', 'fillerCount'].map((key) => {
                    const baseVal =
                      key === 'wpm'
                        ? compareData.base.wpm
                        : key === 'fillerCount'
                        ? compareData.base.fillerCount
                        : compareData.base.scores[key as keyof typeof compareData.base.scores] ?? 0;
                    const tgtVal =
                      key === 'wpm'
                        ? compareData.target.wpm
                        : key === 'fillerCount'
                        ? compareData.target.fillerCount
                        : compareData.target.scores[key as keyof typeof compareData.target.scores] ?? 0;
                    const delta = compareData.deltas[key] ?? 0;
                    const good = key === 'fillerCount' ? delta <= 0 : delta >= 0;
                    return (
                      <tr key={key}>
                        <td style={{ textTransform: 'capitalize', color: 'var(--text-primary)', fontWeight: 600 }}>
                          {key === 'fillerCount' ? 'Fillers' : key === 'wpm' ? 'WPM' : key}
                        </td>
                        <td>{baseVal}</td>
                        <td>{tgtVal}</td>
                        <td>
                          <span className={`badge ${good ? 'badge-teal' : 'badge-rose'}`}>
                            {delta > 0 ? '+' : ''}{delta}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Evaluation?"
        description="This permanently removes the evaluation record, scores, transcript, and any retained audio file on disk."
        confirmLabel="Delete Permanently"
        busy={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={confirmDelete}
      />
    </div>
  );
}
