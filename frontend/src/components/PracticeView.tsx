import { useEffect, useState } from 'react';
import {
  Briefcase,
  Presentation,
  CalendarCheck,
  Shuffle,
  Clock,
  ArrowRight,
  Flame,
  AlertCircle,
  CheckCircle2,
  Plus,
} from 'lucide-react';
import { api } from '../lib/api';
import type {
  DailyCompletion,
  DailyTopic,
  InterviewQuestion,
  PracticeContext,
  PresentationTopic,
} from '../types/api';

interface PracticeViewProps {
  initialTab?: 'interview' | 'presentation' | 'daily';
  defaultDailyDuration?: number;
  onStartPractice: (ctx: PracticeContext) => void;
}

export function PracticeView({
  initialTab = 'interview',
  defaultDailyDuration = 60,
  onStartPractice,
}: PracticeViewProps) {
  const [tab, setTab] = useState<'interview' | 'presentation' | 'daily'>(initialTab);
  const [questions, setQuestions] = useState<InterviewQuestion[]>([]);
  const [iqCategory, setIqCategory] = useState<string>('all');
  const [presTopics, setPresTopics] = useState<PresentationTopic[]>([]);
  const [customTopic, setCustomTopic] = useState('');
  const [customPrompt, setCustomPrompt] = useState('');
  const [customDuration, setCustomDuration] = useState(90);

  const [dailyTopic, setDailyTopic] = useState<DailyTopic | null>(null);
  const [dailyDuration, setDailyDuration] = useState(defaultDailyDuration);
  const [streakDays, setStreakDays] = useState(0);
  const [completions, setCompletions] = useState<DailyCompletion[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    let alive = true;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const [qRes, pRes, dRes] = await Promise.all([
          api.getInterviewQuestions('all'),
          api.getPresentationTopics(),
          api.getDailyTopic('daily'),
        ]);
        if (alive) {
          setQuestions(qRes.questions);
          setPresTopics(pRes.topics);
          setDailyTopic(dRes.topic);
          setStreakDays(dRes.streakDays);
          setCompletions(dRes.recentCompletions);
        }
      } catch (err) {
        if (alive) setError(err instanceof Error ? err.message : 'Unable to load practice library.');
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  const rollRandomTopic = async () => {
    try {
      const res = await api.getDailyTopic('random');
      setDailyTopic(res.topic);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not fetch random topic.');
    }
  };

  const filteredQuestions =
    iqCategory === 'all' ? questions : questions.filter((q) => q.category.toLowerCase() === iqCategory.toLowerCase());

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="page-intro">
        <div>
          <h1>Practice Modes</h1>
          <p>Structured exercises routed through the same acoustic, scoring, and coaching engine.</p>
        </div>
      </div>

      <div className="tabs">
        <button className={`tab ${tab === 'interview' ? 'active' : ''}`} onClick={() => setTab('interview')}>
          <Briefcase size={14} /> Interview Practice
        </button>
        <button className={`tab ${tab === 'presentation' ? 'active' : ''}`} onClick={() => setTab('presentation')}>
          <Presentation size={14} /> Presentation Practice
        </button>
        <button className={`tab ${tab === 'daily' ? 'active' : ''}`} onClick={() => setTab('daily')}>
          <CalendarCheck size={14} /> Daily Speaking
        </button>
      </div>

      {error && (
        <div className="banner banner-error">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="grid-2">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="skeleton" style={{ height: 150 }} />
          ))}
        </div>
      ) : (
        <>
          {/* INTERVIEW PRACTICE */}
          {tab === 'interview' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {['all', 'HR', 'Technical', 'General'].map((cat) => (
                  <button
                    key={cat}
                    className={`btn btn-sm ${iqCategory === cat ? 'btn-primary' : 'btn-secondary'}`}
                    onClick={() => setIqCategory(cat)}
                  >
                    {cat === 'all' ? 'All Questions' : cat}
                  </button>
                ))}
              </div>
              <div className="banner banner-info">
                <Briefcase size={16} />
                <span>
                  Interview Practice evaluates <strong>answer content structure</strong> (context, action, measurable result) separately from your <strong>spoken communication score</strong>.
                </span>
              </div>
              <div className="grid-2">
                {filteredQuestions.map((q) => (
                  <div key={q.id} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                    <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                      <span className="badge badge-neutral">{q.category}</span>
                      <span className="badge badge-neutral">{q.difficulty}</span>
                      <span className="badge badge-teal">
                        <Clock size={11} /> {q.suggestedDurationSeconds}s
                      </span>
                    </div>
                    <h3 style={{ fontSize: '0.98rem', lineHeight: 1.4 }}>{q.question}</h3>
                    <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem', flex: 1 }}>{q.focus}</p>
                    <div>
                      <button
                        className="btn btn-primary btn-sm"
                        onClick={() =>
                          onStartPractice({
                            mode: 'interview',
                            category: q.category,
                            topic: `${q.category} Interview`,
                            topicId: q.id,
                            promptText: q.question,
                            targetDurationSeconds: q.suggestedDurationSeconds,
                            expectedKeywords: q.keywords,
                          })
                        }
                      >
                        Practice Answer <ArrowRight size={13} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* PRESENTATION PRACTICE */}
          {tab === 'presentation' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
              <div className="card">
                <div className="card-header">
                  <div>
                    <h3 className="card-title">Define Your Own Presentation Topic</h3>
                    <p className="card-desc">Set a custom topic and target duration to evaluate pacing, signposting, and filler control.</p>
                  </div>
                </div>
                <div className="grid-2" style={{ marginBottom: 12 }}>
                  <div>
                    <label className="field-label" htmlFor="pres-topic">Topic Title</label>
                    <input
                      id="pres-topic"
                      className="input"
                      placeholder="e.g., Q4 Engineering Roadmap Update"
                      value={customTopic}
                      onChange={(e) => setCustomTopic(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="field-label" htmlFor="pres-dur">Target Duration (seconds)</label>
                    <select
                      id="pres-dur"
                      className="select"
                      value={customDuration}
                      onChange={(e) => setCustomDuration(Number(e.target.value))}
                    >
                      <option value={60}>60 seconds</option>
                      <option value={90}>90 seconds</option>
                      <option value={120}>2 minutes</option>
                      <option value={180}>3 minutes</option>
                      <option value={300}>5 minutes</option>
                    </select>
                  </div>
                </div>
                <div style={{ marginBottom: 14 }}>
                  <label className="field-label" htmlFor="pres-notes">Brief / Objective (Optional)</label>
                  <textarea
                    id="pres-notes"
                    className="textarea"
                    style={{ minHeight: 68 }}
                    placeholder="Key takeaway or audience you are presenting to..."
                    value={customPrompt}
                    onChange={(e) => setCustomPrompt(e.target.value)}
                  />
                </div>
                <button
                  className="btn btn-primary"
                  disabled={!customTopic.trim()}
                  onClick={() =>
                    onStartPractice({
                      mode: 'presentation',
                      category: 'Custom',
                      topic: customTopic.trim(),
                      promptText: customPrompt.trim() || customTopic.trim(),
                      targetDurationSeconds: customDuration,
                    })
                  }
                >
                  <Plus size={15} /> Start Custom Presentation
                </button>
              </div>

              <div className="grid-3">
                {presTopics.map((t) => (
                  <div key={t.id} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                      <span className="badge badge-amber">{t.category}</span>
                      <span className="badge badge-teal"><Clock size={11} /> {t.suggestedDurationSeconds}s</span>
                    </div>
                    <h3 style={{ fontSize: '0.96rem' }}>{t.title}</h3>
                    <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem', flex: 1 }}>{t.prompt}</p>
                    <div>
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() =>
                          onStartPractice({
                            mode: 'presentation',
                            category: t.category,
                            topic: t.title,
                            topicId: t.id,
                            promptText: t.prompt,
                            targetDurationSeconds: t.suggestedDurationSeconds,
                          })
                        }
                      >
                        Start Briefing <ArrowRight size={13} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* DAILY SPEAKING PRACTICE */}
          {tab === 'daily' && (
            <div className="grid-asymmetric">
              <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className="badge badge-teal">Today&apos;s Prompt</span>
                  <span className="badge badge-amber">
                    <Flame size={12} /> {streakDays}-day streak
                  </span>
                </div>
                {dailyTopic && (
                  <>
                    <div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--teal-light)', fontWeight: 600, marginBottom: 4 }}>
                        {dailyTopic.category}
                      </div>
                      <h3 style={{ fontSize: '1.15rem', marginBottom: 8 }}>{dailyTopic.title}</h3>
                      <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>{dailyTopic.prompt}</p>
                    </div>
                    {dailyTopic.selectionReason && (
                      <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', padding: '8px 10px', borderRadius: 8, background: 'var(--bg-base)', border: '1px solid var(--border)' }}>
                        {dailyTopic.selectionReason}
                      </div>
                    )}
                    <div>
                      <label className="field-label" htmlFor="daily-dur">Practice Duration</label>
                      <select
                        id="daily-dur"
                        className="select"
                        value={dailyDuration}
                        onChange={(e) => setDailyDuration(Number(e.target.value))}
                      >
                        <option value={30}>30 seconds</option>
                        <option value={45}>45 seconds</option>
                        <option value={60}>60 seconds</option>
                        <option value={90}>90 seconds</option>
                        <option value={120}>120 seconds</option>
                      </select>
                    </div>
                    <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                      <button
                        className="btn btn-primary"
                        onClick={() =>
                          onStartPractice({
                            mode: 'daily',
                            category: dailyTopic.category,
                            topic: dailyTopic.title,
                            topicId: dailyTopic.id,
                            promptText: dailyTopic.prompt,
                            targetDurationSeconds: dailyDuration,
                          })
                        }
                      >
                        Start Daily Session <ArrowRight size={14} />
                      </button>
                      <button className="btn btn-secondary" onClick={rollRandomTopic}>
                        <Shuffle size={14} /> Random Topic
                      </button>
                    </div>
                  </>
                )}
              </div>

              <div className="card">
                <div className="card-header">
                  <div>
                    <h3 className="card-title">Completed Daily Exercises</h3>
                    <p className="card-desc">Tracked automatically when you finish a Daily Speaking evaluation.</p>
                  </div>
                  <span className="badge badge-neutral">{completions.length} completed</span>
                </div>
                {completions.length === 0 ? (
                  <div className="empty-state" style={{ padding: '32px 20px' }}>
                    <div className="empty-icon"><CalendarCheck size={22} /></div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.88rem' }}>
                      Complete today&apos;s speaking prompt to start your daily practice log.
                    </p>
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {completions.map((c) => (
                      <div
                        key={c.id}
                        style={{
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          padding: '10px 12px',
                          borderRadius: 10,
                          background: 'var(--bg-base)',
                          border: '1px solid var(--border)',
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                          <CheckCircle2 size={16} color="var(--teal)" />
                          <div>
                            <div style={{ fontWeight: 600, fontSize: '0.86rem' }}>{c.topicTitle}</div>
                            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                              {c.practiceDate} · {c.category} · {Math.round(c.actualDurationSeconds)}s / {c.targetDurationSeconds}s
                            </div>
                          </div>
                        </div>
                        <span className="badge badge-teal">{c.overallScore}/100</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
