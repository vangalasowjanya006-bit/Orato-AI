import { useEffect, useRef, useState } from 'react';
import {
  Mic,
  Square,
  Upload,
  FileAudio,
  Loader2,
  AlertCircle,
  CheckCircle2,
  Sparkles,
  X,
  Clock,
  ShieldCheck,
} from 'lucide-react';
import { api, formatModeLabel } from '../lib/api';
import type { EvaluationRecord, PracticeContext } from '../types/api';

interface EvaluationViewProps {
  context?: PracticeContext | null;
  defaultLanguage?: string;
  defaultRetainAudio?: boolean;
  onClearContext?: () => void;
  onComplete: (record: EvaluationRecord) => void;
  onNotify: (type: 'success' | 'error' | 'info', msg: string) => void;
}

const SUPPORTED_EXTS = ['.wav', '.mp3', '.m4a', '.ogg', '.webm'];
const MAX_SIZE_BYTES = 20 * 1024 * 1024;

export function EvaluationView({
  context,
  defaultLanguage = 'auto',
  defaultRetainAudio = true,
  onClearContext,
  onComplete,
  onNotify,
}: EvaluationViewProps) {
  const [inputMode, setInputMode] = useState<'record' | 'upload'>('record');
  const [isRecording, setIsRecording] = useState(false);
  const [recordSeconds, setRecordSeconds] = useState(0);
  const [micLevel, setMicLevel] = useState(0);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [language, setLanguage] = useState(defaultLanguage);
  const [retainAudio, setRetainAudio] = useState(defaultRetainAudio);
  const [error, setError] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);

  const [processing, setProcessing] = useState(false);
  const [phase, setPhase] = useState<'idle' | 'uploading' | 'analyzing' | 'done'>('idle');
  const [elapsedSec, setElapsedSec] = useState(0);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const elapsedTimerRef = useRef<number | null>(null);
  const submitLockRef = useRef(false);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setLanguage(defaultLanguage);
  }, [defaultLanguage]);

  useEffect(() => {
    setRetainAudio(defaultRetainAudio);
  }, [defaultRetainAudio]);

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
      if (elapsedTimerRef.current) window.clearInterval(elapsedTimerRef.current);
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      if (audioCtxRef.current) audioCtxRef.current.close().catch(() => {});
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const validateAndAttach = (file: File) => {
    setError(null);
    if (file.size === 0) {
      setError('The selected audio file is empty.');
      return;
    }
    if (file.size > MAX_SIZE_BYTES) {
      setError('File exceeds the 20MB maximum upload limit.');
      return;
    }
    if (file.name.length > 100) {
      setError('Filename exceeds the 100-character limit.');
      return;
    }
    const dot = file.name.lastIndexOf('.');
    const ext = dot >= 0 ? file.name.slice(dot).toLowerCase() : '';
    if (!SUPPORTED_EXTS.includes(ext)) {
      setError(`Unsupported format '${ext || 'unknown'}'. Use WAV, MP3, M4A, OGG, or WEBM.`);
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const stopMeter = () => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    setMicLevel(0);
  };

  const startRecording = async () => {
    setError(null);
    chunksRef.current = [];
    setRecordSeconds(0);

    if (!navigator.mediaDevices?.getUserMedia) {
      setError('Your browser does not support microphone recording. Try uploading an audio file.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType =
        MediaRecorder.isTypeSupported('audio/webm')
          ? 'audio/webm'
          : MediaRecorder.isTypeSupported('audio/ogg')
          ? 'audio/ogg'
          : MediaRecorder.isTypeSupported('audio/mp4')
          ? 'audio/mp4'
          : '';

      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;

      try {
        const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        const ctx = new AudioCtx();
        audioCtxRef.current = ctx;
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        const src = ctx.createMediaStreamSource(stream);
        src.connect(analyser);
        const data = new Uint8Array(analyser.frequencyBinCount);
        const tick = () => {
          analyser.getByteTimeDomainData(data);
          let sum = 0;
          for (let i = 0; i < data.length; i++) {
            const v = (data[i] - 128) / 128;
            sum += v * v;
          }
          setMicLevel(Math.min(1, Math.sqrt(sum / data.length) * 3.8));
          rafRef.current = requestAnimationFrame(tick);
        };
        tick();
      } catch {
        // Optional meter — recording still works if AudioContext is unavailable
      }

      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      recorder.onstop = () => {
        stopMeter();
        stream.getTracks().forEach((t) => t.stop());
        const resolvedMime = recorder.mimeType || mimeType || 'audio/webm';
        const ext = resolvedMime.includes('ogg')
          ? '.ogg'
          : resolvedMime.includes('mp4') || resolvedMime.includes('m4a')
          ? '.m4a'
          : '.webm';
        const blob = new Blob(chunksRef.current, { type: resolvedMime });
        const file = new File([blob], `recording_${Date.now()}${ext}`, { type: resolvedMime });
        validateAndAttach(file);
      };

      recorder.start();
      setIsRecording(true);
      timerRef.current = window.setInterval(() => setRecordSeconds((s) => s + 1), 1000);
    } catch {
      setError('Microphone access denied. Please enable permissions in your browser or upload a file.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      if (timerRef.current) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
    }
  };

  const clearSelection = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(null);
    setPreviewUrl(null);
    setError(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const runAnalysis = async () => {
    if (!selectedFile || submitLockRef.current || processing || isRecording) return;
    submitLockRef.current = true;
    setError(null);
    setProcessing(true);
    setElapsedSec(0);
    setPhase('uploading');
    const startedAt = Date.now();
    elapsedTimerRef.current = window.setInterval(() => {
      setElapsedSec(Math.floor((Date.now() - startedAt) / 1000));
    }, 500);
    try {
      const uploadRes = await api.uploadAudio(selectedFile);
      setPhase('analyzing');
      const result = await api.analyzeSpeech({
        fileId: uploadRes.file_id,
        language,
        context: context || undefined,
        retainAudio,
      });
      setPhase('done');
      const totalSec = result.timings?.totalMs ? ` in ${(result.timings.totalMs / 1000).toFixed(1)}s` : '';
      onNotify('success', `Speech evaluation complete${totalSec}.`);
      onComplete(result);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Speech evaluation failed.';
      setError(msg);
      onNotify('error', msg);
      setPhase('idle');
    } finally {
      if (elapsedTimerRef.current) {
        window.clearInterval(elapsedTimerRef.current);
        elapsedTimerRef.current = null;
      }
      submitLockRef.current = false;
      setProcessing(false);
    }
  };

  const formatTimer = (sec: number) =>
    `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;
  const targetSec = context?.targetDurationSeconds;

  const pipelineSteps = [
    { label: 'Audio Decode & Waveform', active: phase === 'uploading' || phase === 'analyzing', done: phase === 'done' },
    { label: 'Whisper Speech-to-Text', active: phase === 'analyzing', done: phase === 'done' },
    { label: '5-Pillar Scoring & Coaching', active: phase === 'analyzing', done: phase === 'done' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="page-intro">
        <div>
          <h1>{context ? `${formatModeLabel(context.mode)} Studio` : 'Speech Evaluation Studio'}</h1>
          <p>Capture live audio or upload a recording for transcription, acoustic metrics, scoring, and coaching.</p>
        </div>
        {context && onClearContext && (
          <button className="btn btn-secondary btn-sm" onClick={onClearContext} title="Switch to Free Speech">
            <X size={14} /> Clear Prompt
          </button>
        )}
      </div>

      {context && (
        <div className="banner banner-info">
          <Clock size={16} style={{ marginTop: 2, flexShrink: 0, color: 'var(--teal-light)' }} />
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4, flexWrap: 'wrap' }}>
              <strong style={{ fontSize: '0.86rem' }}>{context.topic || formatModeLabel(context.mode)}</strong>
              {context.category && <span className="badge badge-neutral">{context.category}</span>}
              {targetSec && <span className="badge badge-teal">Target {targetSec}s</span>}
            </div>
            {context.promptText && (
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.82rem' }}>{context.promptText}</p>
            )}
          </div>
        </div>
      )}

      {/* Two-Panel Studio Layout */}
      <div className="grid-studio">
        {/* Left: Recording / Upload Stage */}
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border)' }}>
            <div className="tabs" style={{ borderBottom: 'none' }}>
              <button
                className={`tab ${inputMode === 'record' ? 'active' : ''}`}
                onClick={() => setInputMode('record')}
                disabled={isRecording || processing}
              >
                <Mic size={14} /> Record Audio
              </button>
              <button
                className={`tab ${inputMode === 'upload' ? 'active' : ''}`}
                onClick={() => setInputMode('upload')}
                disabled={isRecording || processing}
              >
                <Upload size={14} /> Upload File
              </button>
            </div>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)', paddingBottom: 8 }}>
              WAV · MP3 · M4A · OGG · WEBM
            </span>
          </div>

          {inputMode === 'record' && (
            <div
              style={{
                padding: '44px 20px',
                borderRadius: 'var(--radius-md)',
                background: 'var(--bg-base)',
                border: '1px solid var(--border)',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                textAlign: 'center',
              }}
            >
              <div
                className={`tabular ${isRecording ? '' : ''}`}
                style={{
                  fontFamily: 'var(--font-display)',
                  fontSize: '2.6rem',
                  fontWeight: 700,
                  letterSpacing: '0.02em',
                  color: isRecording ? 'var(--text-primary)' : 'var(--text-secondary)',
                  marginBottom: 6,
                }}
              >
                {formatTimer(recordSeconds)}
                {targetSec && isRecording && (
                  <span style={{ fontSize: '1.1rem', color: 'var(--text-muted)', fontWeight: 500 }}>
                    {' '}/ {formatTimer(targetSec)}
                  </span>
                )}
              </div>

              <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem', marginBottom: 24 }}>
                {isRecording ? 'Recording in progress. Click Stop when finished.' : 'Speak naturally for 20–90 seconds for reliable acoustic metrics.'}
              </p>

              {/* Level Bars */}
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 4, height: 26, marginBottom: 24 }}>
                {Array.from({ length: 18 }).map((_, i) => {
                  const weight = 1 - Math.abs(i - 8.5) / 10;
                  const h = isRecording ? Math.max(4, Math.round(micLevel * 26 * weight + 4)) : 4;
                  return (
                    <div
                      key={i}
                      style={{
                        width: 3,
                        height: `${h}px`,
                        borderRadius: 2,
                        background: isRecording ? (micLevel > 0.72 ? 'var(--rose)' : 'var(--teal)') : '#282830',
                        transition: 'height 0.08s ease',
                      }}
                    />
                  );
                })}
              </div>

              <button
                className={isRecording ? 'recording-active btn btn-danger btn-lg' : 'btn btn-primary btn-lg'}
                onClick={isRecording ? stopRecording : startRecording}
                disabled={processing}
                style={{ minWidth: 180 }}
              >
                {isRecording ? (
                  <><Square size={14} /> Stop Recording</>
                ) : (
                  <><Mic size={15} /> Start Recording</>
                )}
              </button>
            </div>
          )}

          {inputMode === 'upload' && (
            <div
              onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragActive(false);
                const f = e.dataTransfer.files?.[0];
                if (f) validateAndAttach(f);
              }}
              onClick={() => fileInputRef.current?.click()}
              style={{
                padding: '56px 24px',
                textAlign: 'center',
                borderRadius: 'var(--radius-md)',
                border: `1px dashed ${dragActive ? 'var(--teal)' : 'var(--border-strong)'}`,
                background: dragActive ? 'var(--teal-soft)' : 'var(--bg-base)',
                cursor: 'pointer',
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".wav,.mp3,.m4a,.ogg,.webm"
                style={{ display: 'none' }}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) validateAndAttach(f);
                }}
              />
              <div className="empty-icon"><Upload size={20} /></div>
              <h3 style={{ fontSize: '0.96rem', marginBottom: 4 }}>Drop audio file here</h3>
              <p style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                or click to browse from your computer (maximum 20 MB)
              </p>
            </div>
          )}

          {error && (
            <div className="banner banner-error">
              <AlertCircle size={15} style={{ flexShrink: 0, marginTop: 1 }} />
              <span>{error}</span>
            </div>
          )}

          {selectedFile && previewUrl && (
            <div
              style={{
                padding: 14,
                borderRadius: 'var(--radius-md)',
                background: 'var(--bg-base)',
                border: '1px solid var(--border)',
                display: 'flex',
                flexDirection: 'column',
                gap: 10,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
                  <FileAudio size={18} color="var(--teal-light)" style={{ flexShrink: 0 }} />
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 600, fontSize: '0.84rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {selectedFile.name}
                    </div>
                    <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
                      {selectedFile.size / (1024 * 1024) >= 1
                        ? `${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB`
                        : `${Math.max(1, Math.round(selectedFile.size / 1024))} KB`} · Ready
                    </div>
                  </div>
                </div>
                <button className="btn btn-secondary btn-sm" onClick={clearSelection} disabled={processing}>
                  Remove
                </button>
              </div>
              <audio src={previewUrl} controls style={{ width: '100%', height: 34 }} />
            </div>
          )}
        </div>

        {/* Right: Session Configuration Rail */}
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 18, height: 'fit-content' }}>
          <div>
            <h2 className="card-title">Session Configuration</h2>
            <p className="card-desc">Controls passed directly to Whisper &amp; storage.</p>
          </div>

          <div>
            <label className="field-label" htmlFor="eval-lang">Transcription Language</label>
            <select
              id="eval-lang"
              className="select"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              disabled={processing}
            >
              <option value="auto">Auto Detect (Multilingual)</option>
              <option value="english">English</option>
              <option value="telugu">Telugu (తెలుగు)</option>
              <option value="hindi">Hindi (हिन्दी)</option>
              <option value="tamil">Tamil (தமிழ்)</option>
              <option value="kannada">Kannada (ಕನ್ನಡ)</option>
            </select>
            <p style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: 6 }}>
              Select a language explicitly for best native script accuracy (e.g. Telugu script).
            </p>
          </div>

          <label
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: 9,
              padding: '10px 12px',
              borderRadius: 'var(--radius-sm)',
              border: '1px solid var(--border)',
              background: 'var(--bg-base)',
              cursor: 'pointer',
            }}
          >
            <input
              type="checkbox"
              checked={retainAudio}
              onChange={(e) => setRetainAudio(e.target.checked)}
              disabled={processing}
              style={{ marginTop: 2 }}
            />
            <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: 1.4 }}>
              <ShieldCheck size={13} style={{ display: 'inline', verticalAlign: '-2px', marginRight: 4, color: 'var(--teal-light)' }} />
              Retain audio for history playback
            </span>
          </label>

          <div style={{ borderTop: '1px solid var(--border)', paddingTop: 14 }}>
            <div className="field-label" style={{ marginBottom: 8 }}>Analysis Pipeline</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {pipelineSteps.map((step) => (
                <div key={step.label} style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.78rem', color: step.done ? 'var(--teal-light)' : step.active ? 'var(--text-primary)' : 'var(--text-muted)' }}>
                  {step.done ? (
                    <CheckCircle2 size={13} color="var(--teal)" />
                  ) : step.active ? (
                    <Loader2 size={13} className="spin" color="var(--teal-light)" />
                  ) : (
                    <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#32323B', margin: '0 3.5px' }} />
                  )}
                  <span>{step.label}</span>
                </div>
              ))}
            </div>
            {processing && (
              <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', marginTop: 10 }}>
                {phase === 'uploading' ? 'Uploading recording...' : 'Processing audio & coaching...'} ({elapsedSec}s)
              </div>
            )}
          </div>

          <button
            className="btn btn-primary btn-lg"
            style={{ width: '100%' }}
            disabled={!selectedFile || processing || isRecording}
            onClick={runAnalysis}
          >
            {processing ? (
              <><Loader2 size={15} className="spin" /> Analyzing...</>
            ) : (
              <><Sparkles size={15} /> Analyze Speech</>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
