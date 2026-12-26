import { useState } from 'react';
import {
  ArrowLeft,
  Download,
  Copy,
  Check,
  FileText,
  Sparkles,
  AlertTriangle,
  CheckCircle2,
  TrendingUp,
  Lightbulb,
  Volume2,
  Mic,
  BookOpen,
  Info,
  Target,
} from 'lucide-react';
import { api, formatDuration, formatModeLabel, scoreTone } from '../lib/api';
import { AuthAudio } from './ui/AuthAudio';
import type { EvaluationRecord } from '../types/api';

interface ResultsViewProps {
  record: EvaluationRecord | null;
  onNewEvaluation: () => void;
  onBack?: () => void;
}

export function ResultsView({ record, onNewEvaluation, onBack }: ResultsViewProps) {
  const [copied, setCopied] = useState(false);

  if (!record) {
    return (
      <div className="empty-state">
        <div className="empty-icon"><Mic size={24} /></div>
        <h3 style={{ marginBottom: 6 }}>No evaluation selected</h3>
        <p style={{ color: 'var(--text-secondary)', marginBottom: 18 }}>
          Record a speech or select any saved evaluation from History to view its full scorecard.
        </p>
        <button className="btn btn-primary" onClick={onNewEvaluation}>
          Start Evaluation
        </button>
      </div>
    );
  }

  const { scores, metrics, acoustic, feedback, contentFeedback } = record;
  const overall = scores.overall || 0;
  const ringColor = scoreTone(overall);
  const radius = 58;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - overall / 100);
  const isGemini = record.aiSource === 'gemini';

  const copyTranscript = async () => {
    try {
      await navigator.clipboard.writeText(record.transcript);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard restrictions
    }
  };

  const downloadTxt = () => {
    const blob = new Blob([record.transcript], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `orato_transcript_${record.id.slice(0, 8)}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const pillarRows = [
    {
      name: 'Fluency',
      score: scores.fluency,
      weight: metrics?.weights?.fluency,
      detail: metrics?.fluency?.explanation || `${record.wpm} WPM · ${record.fillerCount} filler(s)`,
    },
    {
      name: 'Clarity',
      score: scores.clarity,
      weight: metrics?.weights?.clarity,
      detail: metrics?.clarity?.explanation || 'Sentence structure and readability metrics.',
    },
    {
      name: 'Vocabulary',
      score: scores.vocabulary,
      weight: metrics?.weights?.vocabulary,
      detail: metrics?.vocabulary?.explanation || 'Word diversity and repetition checks.',
    },
    {
      name: 'Delivery (Acoustic)',
      score: acoustic?.measured ? scores.delivery : null,
      weight: metrics?.weights?.delivery,
      detail: metrics?.delivery?.explanation || 'Audio signal metrics unavailable for this recording.',
    },
    {
      name: 'Grammar',
      score: scores.grammar,
      weight: metrics?.weights?.grammar,
      detail: metrics?.grammar?.explanation || 'Rule-based grammar and structure checks.',
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {/* Action Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6, flexWrap: 'wrap' }}>
            <span className="badge badge-teal">{formatModeLabel(record.practiceMode)}</span>
            {record.promptCategory && <span className="badge badge-neutral">{record.promptCategory}</span>}
            <span className="badge badge-neutral">{record.language}</span>
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>{record.date}</span>
          </div>
          <h2 style={{ fontSize: '1.35rem' }}>
            {record.topic || 'Speech Evaluation Scorecard'}
          </h2>
          {record.promptText && record.promptText !== record.topic && (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.84rem', marginTop: 4 }}>{record.promptText}</p>
          )}
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {onBack && (
            <button className="btn btn-secondary btn-sm" onClick={onBack}>
              <ArrowLeft size={14} /> Back
            </button>
          )}
          <button
            className="btn btn-primary btn-sm"
            onClick={() => {
              api.downloadReportPdf(record.id).catch(() => {});
            }}
          >
            <Download size={14} /> Export PDF Report
          </button>
        </div>
      </div>

      {/* Honest Short Sample or AI Source Banners */}
      {metrics?.shortRecordingNote && (
        <div className="banner banner-warning">
          <AlertTriangle size={16} />
          <span>{metrics.shortRecordingNote}</span>
        </div>
      )}

      <div className={`banner ${isGemini ? 'banner-info' : 'banner-warning'}`}>
        <Sparkles size={16} style={{ marginTop: 2, flexShrink: 0 }} />
        <div>
          <strong>{isGemini ? 'Gemini AI Coaching Active' : 'Local Deterministic Coaching Fallback'}</strong>
          <div style={{ fontSize: '0.79rem', opacity: 0.92, marginTop: 2 }}>
            {record.ai_notice ||
              (isGemini
                ? 'Qualitative coaching generated by Google Gemini. Numeric scores below are always deterministic.'
                : 'Generated locally from measured speech rules because Gemini was unavailable for this session. Numeric scores remain deterministic.')}
          </div>
        </div>
      </div>

      {/* Unified Score Overview Strip */}
      <div className="score-overview">
        <div className="score-overview-left">
          <svg width="132" height="132" viewBox="0 0 144 144">
            <circle cx="72" cy="72" r={radius} stroke="#23232A" strokeWidth="9" fill="none" />
            <circle
              cx="72"
              cy="72"
              r={radius}
              stroke={ringColor}
              strokeWidth="9"
              fill="none"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
              transform="rotate(-90 72 72)"
            />
            <text x="72" y="69" textAnchor="middle" fill="#F2F2F3" fontSize="30" fontWeight="700">
              {overall}
            </text>
            <text x="72" y="88" textAnchor="middle" fill="#6E6E78" fontSize="10" fontWeight="600">
              OVERALL
            </text>
          </svg>
          <div>
            <div style={{ fontSize: '0.96rem', fontWeight: 700, color: ringColor }}>{record.performance_category}</div>
            {metrics?.calculationSummary && (
              <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: 4 }}>
                {metrics.calculationSummary}
              </div>
            )}
          </div>
        </div>

        <div className="score-overview-right">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
            <div>
              <h3 className="card-title">Five-Pillar Evaluation</h3>
              <p className="card-desc">Deterministic, explainable scores weighted into the overall rating.</p>
            </div>
            {scores.pronunciation !== null && scores.pronunciation !== undefined && (
              <span className="badge badge-neutral" title={metrics?.pronunciation?.method}>
                Intelligibility Proxy: {scores.pronunciation}/100
              </span>
            )}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {pillarRows.map((p) => (
              <div key={p.name} style={{ display: 'grid', gridTemplateColumns: '140px minmax(0, 1fr) 62px', alignItems: 'center', gap: 14 }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '0.82rem', color: 'var(--text-primary)' }}>{p.name}</div>
                  {p.weight !== undefined && (
                    <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>{Math.round(p.weight * 100)}% weight</div>
                  )}
                </div>
                <div style={{ minWidth: 0 }}>
                  <div className="bar-track" style={{ marginBottom: 4 }}>
                    <div
                      className="bar-fill"
                      style={{
                        width: `${p.score !== null ? Math.min(100, p.score) : 0}%`,
                        background: p.score !== null ? scoreTone(p.score) : 'transparent',
                      }}
                    />
                  </div>
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={p.detail}>
                    {p.detail}
                  </div>
                </div>
                <strong className="tabular" style={{ textAlign: 'right', color: p.score !== null ? scoreTone(p.score) : 'var(--text-muted)', fontSize: '0.86rem' }}>
                  {p.score !== null ? `${p.score}/100` : 'N/A'}
                </strong>
              </div>
            ))}
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 12, paddingTop: 14, borderTop: '1px solid var(--border)' }}>
            <div>
              <div className="metric-label">Duration</div>
              <strong className="tabular">{formatDuration(record.duration)}</strong>
            </div>
            <div>
              <div className="metric-label">Pace</div>
              <strong className="tabular">{record.wpm} WPM</strong>
            </div>
            <div>
              <div className="metric-label">Fillers</div>
              <strong className="tabular">{record.fillerCount}</strong>
            </div>
            <div>
              <div className="metric-label">Pauses</div>
              <strong className="tabular">{record.pauseCount}</strong>
            </div>
          </div>
        </div>
      </div>

      {/* Audio Replay + Acoustic Signal Panel */}
      {(record.audioAvailable || acoustic?.measured) && (
        <div className="grid-2">
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Acoustic Delivery Metrics</h3>
                <p className="card-desc">Directly measured from the audio waveform — not estimated from text.</p>
              </div>
              <Volume2 size={18} color="var(--teal)" />
            </div>
            {acoustic?.measured ? (
              <>
                {acoustic.waveformBars && acoustic.waveformBars.length > 0 && (
                  <div style={{ display: 'flex', alignItems: 'flex-end', gap: 3, height: 52, marginBottom: 14, padding: '8px 10px', background: 'var(--bg-base)', borderRadius: 10, border: '1px solid var(--border)' }}>
                    {acoustic.waveformBars.map((bar, idx) => (
                      <div
                        key={idx}
                        style={{
                          flex: 1,
                          height: `${Math.max(8, Math.round(bar * 100))}%`,
                          borderRadius: 3,
                          background: 'var(--teal)',
                          opacity: 0.85,
                        }}
                      />
                    ))}
                  </div>
                )}
                <div className="grid-2" style={{ gap: 10 }}>
                  <div style={{ padding: 10, background: 'var(--bg-base)', borderRadius: 8, border: '1px solid var(--border)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>PITCH VARIATION</div>
                    <strong>{acoustic.pitchVariationLabel || 'N/A'}</strong>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                      {acoustic.pitchMeanHz ? `${acoustic.pitchMeanHz} Hz median` : '—'}
                    </div>
                  </div>
                  <div style={{ padding: 10, background: 'var(--bg-base)', borderRadius: 8, border: '1px solid var(--border)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>VOLUME CONSISTENCY</div>
                    <strong>{acoustic.volumeConsistencyScore ?? '—'}/100</strong>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{acoustic.energyLabel || ''}</div>
                  </div>
                  <div style={{ padding: 10, background: 'var(--bg-base)', borderRadius: 8, border: '1px solid var(--border)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>PAUSES</div>
                    <strong>{acoustic.pauseCount ?? 0} total</strong>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                      {acoustic.longPauseCount ?? 0} long (≥1.2s)
                    </div>
                  </div>
                  <div style={{ padding: 10, background: 'var(--bg-base)', borderRadius: 8, border: '1px solid var(--border)' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>RHYTHM / QUALITY</div>
                    <strong>{acoustic.rhythmScore ?? '—'}/100</strong>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{acoustic.audioQualityLabel || 'Good'}</div>
                  </div>
                </div>
              </>
            ) : (
              <p style={{ color: 'var(--text-muted)', fontSize: '0.84rem' }}>
                {acoustic?.reason || 'Acoustic data not recorded for this legacy session.'}
              </p>
            )}

            {record.audioAvailable && record.audioUrl && (
              <div style={{ marginTop: 14 }}>
                <div className="field-label">Recording Playback</div>
                <AuthAudio evalId={record.id} />
              </div>
            )}
          </div>

          {/* Pronunciation Transparency + Separate Content Structure */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {contentFeedback && contentFeedback.contentScore !== undefined && (
              <div className="card" style={{ borderColor: 'var(--teal-border)' }}>
                <div className="card-header">
                  <div>
                    <h3 className="card-title">Answer / Structure Quality</h3>
                    <p className="card-desc">Evaluated separately from spoken communication score.</p>
                  </div>
                  <span className="badge badge-teal">{contentFeedback.contentScore}/100</span>
                </div>
                {contentFeedback.completeness && (
                  <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: 8 }}>
                    Completeness: <strong>{contentFeedback.completeness}</strong>
                  </div>
                )}
                {contentFeedback.timingLabel && (
                  <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: 8 }}>
                    Timing: <strong>{contentFeedback.timingLabel}</strong> ({contentFeedback.actualDurationSeconds}s vs {contentFeedback.targetDurationSeconds}s)
                  </div>
                )}
                <ul style={{ paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 5, fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
                  {(contentFeedback.feedback || []).map((f, idx) => (
                    <li key={idx}>{f}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="card" style={{ flex: 1 }}>
              <div className="card-header">
                <div>
                  <h3 className="card-title">Pronunciation &amp; Intelligibility Note</h3>
                  <p className="card-desc">Transparent scope of phonetic analysis</p>
                </div>
                <Info size={16} color="var(--teal)" />
              </div>
              <p style={{ fontSize: '0.83rem', color: 'var(--text-secondary)', marginBottom: 10 }}>
                {metrics?.pronunciation?.explanation ||
                  'ASR-based intelligibility indicator derived from Whisper decoding clarity and audio quality.'}
              </p>
              <p style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                {metrics?.pronunciation?.method ||
                  'Note: This is an ASR intelligibility proxy and does not claim phoneme-level forced alignment.'}
              </p>
              {metrics?.pronunciation?.complexWordsToVerify && metrics.pronunciation.complexWordsToVerify.length > 0 && (
                <div style={{ marginTop: 10, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  {metrics.pronunciation.complexWordsToVerify.slice(0, 6).map((w) => (
                    <span key={w} className="badge badge-neutral">{w}</span>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Coaching Summary & Pillars */}
      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Communication Coach Assessment</h3>
            <p className="card-desc">
              {isGemini ? 'Generated by Google Gemini from your transcript & metrics' : 'Deterministic feedback from measured speech signals'}
            </p>
          </div>
          <span className={`badge ${isGemini ? 'badge-teal' : 'badge-amber'}`}>
            {isGemini ? 'Gemini AI' : 'Rule-Based Fallback'}
          </span>
        </div>
        <p style={{ color: 'var(--text-primary)', fontSize: '0.93rem', lineHeight: 1.65 }}>
          {feedback.overallAssessment || feedback.summary}
        </p>
      </div>

      <div className="grid-3">
        <div className="card">
          <h4 style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 12, fontSize: '0.94rem' }}>
            <CheckCircle2 size={16} color="var(--teal)" /> Key Strengths
          </h4>
          <ul style={{ paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
            {feedback.strengths.map((s, i) => <li key={i}>{s}</li>)}
          </ul>
        </div>
        <div className="card">
          <h4 style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 12, fontSize: '0.94rem' }}>
            <TrendingUp size={16} color="var(--teal)" /> Weaknesses / Focus
          </h4>
          <ul style={{ paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
            {feedback.improvements.map((s, i) => <li key={i}>{s}</li>)}
          </ul>
        </div>
        <div className="card">
          <h4 style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 12, fontSize: '0.94rem' }}>
            <Lightbulb size={16} color="var(--amber)" /> Improvement Suggestions
          </h4>
          <ul style={{ paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
            {feedback.suggestions.map((s, i) => <li key={i}>{s}</li>)}
          </ul>
        </div>
      </div>

      {/* Sentence Corrections & Vocabulary Upgrades */}
      {(feedback.sentenceCorrections.length > 0 || feedback.vocabularyAlternatives.length > 0) && (
        <div className="grid-2">
          {feedback.sentenceCorrections.length > 0 && (
            <div className="card">
              <h3 className="card-title" style={{ marginBottom: 12 }}>Sentence-Level Corrections</h3>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Original</th>
                      <th>Improved</th>
                      <th>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {feedback.sentenceCorrections.map((c, idx) => (
                      <tr key={idx}>
                        <td style={{ color: '#FDA4AF' }}>{c.original}</td>
                        <td style={{ color: 'var(--teal-light)' }}>{c.corrected}</td>
                        <td>{c.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {feedback.vocabularyAlternatives.length > 0 && (
            <div className="card">
              <h3 className="card-title" style={{ marginBottom: 12, display: 'flex', alignItems: 'center', gap: 7 }}>
                <BookOpen size={16} color="var(--teal)" /> Better Vocabulary Alternatives
              </h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {feedback.vocabularyAlternatives.map((v, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: 10,
                      borderRadius: 8,
                      background: 'var(--bg-base)',
                      border: '1px solid var(--border)',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 4 }}>
                      <span className="badge badge-neutral">{v.word}</span>
                      <span style={{ color: 'var(--text-muted)' }}>→</span>
                      {v.alternatives.map((a) => (
                        <span key={a} className="badge badge-teal">{a}</span>
                      ))}
                    </div>
                    {v.context_tip && (
                      <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>{v.context_tip}</div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Natural Rewrites & Practice Recommendations */}
      {(feedback.naturalRewrites.length > 0 || feedback.practiceRecommendations.length > 0) && (
        <div className="grid-2">
          {feedback.naturalRewrites.length > 0 && (
            <div className="card">
              <h3 className="card-title" style={{ marginBottom: 10 }}>More Natural Phrasing</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {feedback.naturalRewrites.map((rw, idx) => (
                  <div key={idx} style={{ padding: 12, borderRadius: 8, background: 'var(--bg-base)', borderLeft: '3px solid var(--teal)', fontSize: '0.86rem', color: 'var(--text-primary)' }}>
                    &ldquo;{rw}&rdquo;
                  </div>
                ))}
              </div>
            </div>
          )}
          {feedback.practiceRecommendations.length > 0 && (
            <div className="card">
              <h3 className="card-title" style={{ marginBottom: 10, display: 'flex', alignItems: 'center', gap: 7 }}>
                <Target size={16} color="var(--teal)" /> Recommended Practice Drills
              </h3>
              <ul style={{ paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                {feedback.practiceRecommendations.map((p, idx) => (
                  <li key={idx}>{p}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Verbatim Transcript */}
      <div className="card">
        <div className="card-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <FileText size={16} color="var(--teal)" />
            <h3 className="card-title">Verbatim Transcript</h3>
            <span className="badge badge-neutral">{record.wordCount} words</span>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button className="btn btn-secondary btn-sm" onClick={copyTranscript}>
              {copied ? <Check size={13} color="var(--teal)" /> : <Copy size={13} />}
              {copied ? 'Copied' : 'Copy'}
            </button>
            <button className="btn btn-secondary btn-sm" onClick={downloadTxt}>
              <Download size={13} /> .TXT
            </button>
          </div>
        </div>
        <div
          style={{
            padding: 14,
            borderRadius: 10,
            background: 'var(--bg-base)',
            border: '1px solid var(--border)',
            color: 'var(--text-primary)',
            lineHeight: 1.7,
            maxHeight: 240,
            overflowY: 'auto',
            whiteSpace: 'pre-wrap',
          }}
        >
          {record.transcript}
        </div>
      </div>

      <div style={{ display: 'flex', justifyContent: 'center', gap: 10 }}>
        <button className="btn btn-primary" onClick={onNewEvaluation}>
          <Mic size={15} /> Evaluate Another Recording
        </button>
      </div>
    </div>
  );
}
