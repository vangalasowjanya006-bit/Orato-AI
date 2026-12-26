import { useEffect, useState } from 'react';
import { ArrowRight, Mic } from 'lucide-react';

interface LandingViewProps {
  onGetStarted: () => void;
  onLogin: () => void;
}

const SIDE_BARS = [0, 1, 2, 3, 4, 5, 6];
const BASE_WEIGHTS = [1, 0.9, 0.78, 0.66, 0.54, 0.42, 0.3];

export function LandingView({ onGetStarted, onLogin }: LandingViewProps) {
  const [active, setActive] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReduced) return;

    const intervalMs = active ? 110 : hovered ? 160 : 220;
    const id = window.setInterval(() => {
      setTick((t) => t + 1);
    }, intervalMs);
    return () => window.clearInterval(id);
  }, [active, hovered]);

  const computeBarHeight = (distanceIndex: number, side: -1 | 1) => {
    const weight = BASE_WEIGHTS[distanceIndex] ?? 0.3;
    const phase = tick * (active ? 0.85 : 0.42) + distanceIndex * 0.65 + (side === 1 ? 0.4 : 0);
    const wave = (Math.sin(phase) + 1) / 2;
    const harmonic = (Math.sin(phase * 1.9 + 1.1) + 1) / 2;
    const energy = active ? 0.42 + 0.58 * (wave * 0.65 + harmonic * 0.35) : hovered ? 0.32 + 0.44 * wave : 0.22 + 0.26 * wave;
    return Math.round(14 + energy * 76 * weight);
  };

  return (
    <div className="landing-shell">
      {/* Minimal Header */}
      <header className="landing-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 11 }}>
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

        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <button className="btn btn-secondary btn-sm" onClick={onLogin}>
            Login
          </button>
          <button className="btn btn-primary btn-sm" onClick={onGetStarted}>
            Get Started
          </button>
        </div>
      </header>

      {/* Main Centered Hero */}
      <main className="landing-main">
        <div className="landing-grid">
          <div style={{ maxWidth: 520 }}>
            <h1 className="landing-title">
              Clearer speaking, measured across every session.
            </h1>
            <p className="landing-copy">
              Record or upload speech for multilingual transcription, acoustic delivery metrics, five-pillar scoring, structured AI coaching, and downloadable PDF reports.
            </p>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
              <button className="btn btn-primary btn-lg" onClick={onGetStarted}>
                Get Started <ArrowRight size={15} />
              </button>
              <button className="btn btn-secondary btn-lg" onClick={onLogin}>
                Login
              </button>
            </div>
          </div>

          {/* Interactive Speech Visual (simulated visual only, no mic capture) */}
          <div
            className="landing-speech-stage"
            onMouseEnter={() => setHovered(true)}
            onMouseLeave={() => setHovered(false)}
          >
            <div className="landing-wave-row" aria-hidden="true">
              {/* Left waveform bars */}
              <div className="landing-side-bars">
                {[...SIDE_BARS].reverse().map((i) => {
                  const h = computeBarHeight(i, -1);
                  const lit = active || hovered || i <= 2;
                  return (
                    <span
                      key={`l-${i}`}
                      className="landing-eq-bar"
                      style={{
                        height: `${h}px`,
                        background: lit
                          ? active
                            ? i <= 3
                              ? 'var(--accent-hover)'
                              : 'var(--accent)'
                            : 'var(--accent)'
                          : '#26262F',
                        opacity: active ? 0.95 - i * 0.08 : hovered ? 0.78 - i * 0.08 : 0.48 - i * 0.05,
                      }}
                    />
                  );
                })}
              </div>

              {/* Central interactive microphone */}
              <button
                type="button"
                className={`landing-mic-trigger ${active ? 'active' : ''}`}
                onClick={() => setActive((v) => !v)}
                aria-pressed={active}
                aria-label={active ? 'Stop simulated voice preview' : 'Preview interactive voice wave'}
              >
                <span className={`landing-mic-ring ring-outer ${active ? 'active' : ''}`} aria-hidden="true" />
                <span className={`landing-mic-ring ring-inner ${active || hovered ? 'active' : ''}`} aria-hidden="true" />
                <Mic size={31} strokeWidth={1.8} />
              </button>

              {/* Right waveform bars */}
              <div className="landing-side-bars">
                {SIDE_BARS.map((i) => {
                  const h = computeBarHeight(i, 1);
                  const lit = active || hovered || i <= 2;
                  return (
                    <span
                      key={`r-${i}`}
                      className="landing-eq-bar"
                      style={{
                        height: `${h}px`,
                        background: lit
                          ? active
                            ? i <= 3
                              ? 'var(--accent-hover)'
                              : 'var(--accent)'
                            : 'var(--accent)'
                          : '#26262F',
                        opacity: active ? 0.95 - i * 0.08 : hovered ? 0.78 - i * 0.08 : 0.48 - i * 0.05,
                      }}
                    />
                  );
                })}
              </div>
            </div>

            <div className="landing-speech-caption">
              <div className="landing-speech-label">Your Voice, Your Progress</div>
              <div className="landing-speech-hint">
                {active ? 'Simulated voice active · Tap to pause' : 'Tap microphone to preview'}
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
