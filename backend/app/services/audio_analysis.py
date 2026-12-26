import logging
import os
import shutil
import subprocess
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

logger = logging.getLogger(__name__)


def load_mono_audio(filepath: str, target_sr: int = 16000) -> Tuple[np.ndarray, int]:
    """
    Loads audio quickly via soundfile (WAV/FLAC/OGG) with linear resampling to target_sr.
    For compressed browser formats (WEBM/M4A/MP3), decodes via ffmpeg subprocess directly
    (FFMPEG_PATH -> system PATH -> optional imageio-ffmpeg binary).
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Audio file not found: {filepath}")
    if os.path.getsize(filepath) == 0:
        raise ValueError("Empty audio file. Please upload or record valid speech.")

    try:
        import soundfile as sf
        data, sr = sf.read(filepath, dtype="float32", always_2d=True)
        mono = np.mean(data, axis=1).astype(np.float32)
        if sr != target_sr and len(mono) > 1 and sr > 0:
            new_len = max(1, int(round(len(mono) * target_sr / sr)))
            x_old = np.linspace(0.0, 1.0, len(mono), endpoint=False)
            x_new = np.linspace(0.0, 1.0, new_len, endpoint=False)
            mono = np.interp(x_new, x_old, mono).astype(np.float32)
            sr = target_sr
        return mono, int(sr)
    except Exception as sf_exc:
        ffmpeg_bin = os.environ.get("FFMPEG_PATH") or shutil.which("ffmpeg")
        if not ffmpeg_bin:
            try:
                import imageio_ffmpeg
                ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
            except Exception:
                ffmpeg_bin = None
        if not ffmpeg_bin:
            raise ValueError(
                "This audio format requires FFmpeg on the server (WAV/FLAC/OGG work natively). "
                "Install FFmpeg, set FFMPEG_PATH, or run via Docker for WEBM/M4A/MP3 decoding."
            ) from sf_exc
        cmd = [
            ffmpeg_bin,
            "-v", "error",
            "-i", filepath,
            "-f", "f32le",
            "-acodec", "pcm_f32le",
            "-ac", "1",
            "-ar", str(target_sr),
            "pipe:1",
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        if proc.returncode != 0 or not proc.stdout:
            err_msg = proc.stderr.decode("utf-8", errors="ignore").strip()[:200]
            raise ValueError(f"Unable to decode compressed audio file via FFmpeg: {err_msg or 'invalid stream'}") from sf_exc
        mono = np.frombuffer(proc.stdout, dtype=np.float32).copy()
        return mono, int(target_sr)


# Backwards-compatible internal alias
_load_mono_audio = load_mono_audio


def _frame_rms(y: np.ndarray, frame_length: int = 1024, hop_length: int = 512) -> np.ndarray:
    if len(y) < frame_length:
        return np.array([float(np.sqrt(np.mean(y ** 2) + 1e-12))], dtype=np.float32)
    num_frames = 1 + (len(y) - frame_length) // hop_length
    strides = (y.strides[0] * hop_length, y.strides[0])
    frames = np.lib.stride_tricks.as_strided(y, shape=(num_frames, frame_length), strides=strides)
    return np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1)).astype(np.float32)


def _split_non_silent(
    y: np.ndarray,
    sr: int,
    top_db: float = 28.0,
    frame_length: int = 2048,
    hop_length: int = 512,
) -> List[Tuple[int, int]]:
    """Energy-based speech/silence segmentation equivalent to librosa.effects.split without Numba overhead."""
    rms = _frame_rms(y, frame_length=frame_length, hop_length=hop_length)
    ref = float(np.max(rms)) if len(rms) else 0.0
    if ref <= 1e-6:
        return []
    db = 20.0 * np.log10(np.maximum(rms, 1e-6) / ref)
    non_silent = db > -top_db

    intervals: List[Tuple[int, int]] = []
    in_seg = False
    seg_start = 0
    for idx, flag in enumerate(non_silent):
        if flag and not in_seg:
            in_seg = True
            seg_start = idx * hop_length
        elif not flag and in_seg:
            in_seg = False
            seg_end = min(len(y), idx * hop_length + frame_length)
            intervals.append((seg_start, seg_end))
    if in_seg:
        intervals.append((seg_start, len(y)))
    return intervals


def _estimate_f0_autocorr(
    y: np.ndarray,
    sr: int,
    fmin: float = 65.0,
    fmax: float = 400.0,
    frame_length: int = 1024,
    hop_length: int = 512,
) -> np.ndarray:
    """Vectorized batched FFT autocorrelation F0 pitch estimator (deterministic, zero Python frame loop)."""
    if len(y) < frame_length:
        return np.array([], dtype=np.float32)

    min_lag = max(1, int(sr / fmax))
    max_lag = min(frame_length - 1, int(sr / fmin))
    if min_lag >= max_lag:
        return np.array([], dtype=np.float32)

    num_frames = 1 + (len(y) - frame_length) // hop_length
    if num_frames <= 0:
        return np.array([], dtype=np.float32)

    # Ensure contiguous float32 view for strided framing
    y_c = np.ascontiguousarray(y, dtype=np.float32)
    strides = (y_c.strides[0] * hop_length, y_c.strides[0])
    all_frames = np.lib.stride_tricks.as_strided(y_c, shape=(num_frames, frame_length), strides=strides)

    energy = np.sqrt(np.mean(all_frames.astype(np.float64) ** 2, axis=1)).astype(np.float32)
    energy_thresh = max(0.01, float(np.mean(energy)) * 0.45)
    active_mask = energy >= energy_thresh
    if not np.any(active_mask):
        return np.array([], dtype=np.float32)

    active_frames = all_frames[active_mask].astype(np.float32, copy=True)
    active_frames -= np.mean(active_frames, axis=1, keepdims=True)
    window = np.hanning(frame_length).astype(np.float32)
    active_frames *= window

    n_fft = 1 << int(np.ceil(np.log2(frame_length * 2)))
    spec = np.fft.rfft(active_frames, n=n_fft, axis=1)
    acf = np.fft.irfft(spec * np.conj(spec), n=n_fft, axis=1)[:, : max_lag + 1]

    acf0 = acf[:, 0]
    valid_energy = acf0 > 1e-8
    if not np.any(valid_energy):
        return np.array([], dtype=np.float32)

    norm_acf = acf[valid_energy] / acf0[valid_energy, None]
    search = norm_acf[:, min_lag : max_lag + 1]
    peak_offsets = np.argmax(search, axis=1)
    peak_vals = search[np.arange(len(search)), peak_offsets]

    voiced_mask = peak_vals >= 0.42
    if not np.any(voiced_mask):
        return np.array([], dtype=np.float32)

    lags = min_lag + peak_offsets[voiced_mask]
    freqs = (sr / lags).astype(np.float32)
    return freqs[(freqs >= 70.0) & (freqs <= 380.0)]


def analyze_audio_acoustics(
    filepath: str,
    preloaded_audio: Optional[Tuple[np.ndarray, int]] = None,
) -> Dict[str, Any]:
    """
    Extracts real acoustic delivery metrics directly from the audio waveform.
    Accepts optional preloaded (y, sr) tuple to avoid decoding the same file twice.
    Never fabricates values when audio is too short or unvoiced.
    """
    try:
        if preloaded_audio is not None:
            y, sr = preloaded_audio
        else:
            y, sr = load_mono_audio(filepath, target_sr=16000)
    except Exception as exc:
        logger.warning("Acoustic analysis could not load audio '%s': %s", os.path.basename(filepath), exc)
        return {
            "measured": False,
            "reason": "Unable to decode audio signal for acoustic inspection.",
        }

    if y is None or len(y) == 0 or sr <= 0:
        return {
            "measured": False,
            "reason": "Audio stream is empty.",
        }

    duration = float(len(y) / sr)
    peak_amp = float(np.max(np.abs(y)))
    if peak_amp < 1e-4:
        return {
            "measured": False,
            "durationSeconds": round(duration, 2),
            "reason": "Audio signal is near-silent.",
        }

    # 1. RMS Energy & Volume Consistency
    rms = _frame_rms(y, frame_length=1024, hop_length=512)
    rms_mean = float(np.mean(rms))
    rms_std = float(np.std(rms))
    rms_max = float(np.max(rms))
    ref_rms = max(rms_max, 1e-6)
    rms_db = 20.0 * np.log10(np.maximum(rms, 1e-6) / ref_rms)

    active_mask = rms > max(rms_mean * 0.25, 0.005)
    active_rms = rms[active_mask] if np.any(active_mask) else rms
    active_rms_cv = float(np.std(active_rms) / (np.mean(active_rms) + 1e-6))
    if active_rms_cv <= 0.75:
        volume_consistency = int(max(45, min(100, 100 - max(0.0, active_rms_cv - 0.35) * 90)))
    else:
        volume_consistency = int(max(20, min(80, 100 - (active_rms_cv - 0.35) * 85)))

    clipped_ratio = float(np.mean(np.abs(y) > 0.98))

    # 2. Pause & Speech Continuity Distribution
    non_silent_intervals = _split_non_silent(y, sr, top_db=28.0, frame_length=2048, hop_length=512)
    speaking_duration = 0.0
    pause_durations: List[float] = []
    if non_silent_intervals:
        prev_end = non_silent_intervals[0][0]
        for start, end in non_silent_intervals:
            speaking_duration += (end - start) / sr
            gap_sec = (start - prev_end) / sr
            if gap_sec >= 0.35:
                pause_durations.append(float(gap_sec))
            prev_end = end
    else:
        speaking_duration = duration

    long_pauses = [p for p in pause_durations if p >= 1.2]
    speech_ratio = max(0.0, min(1.0, speaking_duration / max(duration, 0.01)))
    avg_pause_duration = float(np.mean(pause_durations)) if pause_durations else 0.0
    max_pause_duration = float(np.max(pause_durations)) if pause_durations else 0.0

    segment_lengths = [(end - start) / sr for start, end in non_silent_intervals]
    if len(segment_lengths) >= 2:
        seg_cv = float(np.std(segment_lengths) / (np.mean(segment_lengths) + 1e-6))
        rhythm_score = int(max(30, min(100, 100 - max(0.0, seg_cv - 0.4) * 55)))
    elif duration < 3.0:
        rhythm_score = 72
    else:
        rhythm_score = 65

    # 3. Pitch Variation (F0 via vectorized FFT autocorrelation on up to first 90s)
    pitch_mean_hz: float | None = None
    pitch_std_hz: float | None = None
    pitch_range_hz: float | None = None
    pitch_variation_label = "Insufficient voiced speech"
    pitch_score = 70

    try:
        y_pitch = y[: sr * 90]
        if len(y_pitch) >= sr * 0.5:
            voiced_f0 = _estimate_f0_autocorr(y_pitch, sr)
            if len(voiced_f0) >= 8:
                pitch_mean_hz = float(np.median(voiced_f0))
                q10, q90 = np.percentile(voiced_f0, [10, 90])
                trimmed = voiced_f0[(voiced_f0 >= q10) & (voiced_f0 <= q90)]
                if len(trimmed) >= 5:
                    pitch_std_hz = float(np.std(trimmed))
                    pitch_range_hz = float(q90 - q10)
                    pitch_cv = pitch_std_hz / (pitch_mean_hz + 1e-6)
                    if pitch_cv < 0.08:
                        pitch_variation_label = "Monotone"
                        pitch_score = int(max(40, 50 + pitch_cv * 250))
                    elif pitch_cv <= 0.28:
                        pitch_variation_label = "Expressive"
                        pitch_score = int(min(100, 82 + (0.18 - abs(pitch_cv - 0.18)) * 180))
                    else:
                        pitch_variation_label = "Highly Variable"
                        pitch_score = int(max(55, 88 - (pitch_cv - 0.28) * 110))
    except Exception as exc:
        logger.debug("Pitch estimation skipped: %s", exc)

    # 4. Speech Energy Rating
    energy_index = int(max(10, min(100, (rms_mean / 0.10) * 85)))
    if rms_mean < 0.015:
        energy_label = "Soft / Low Energy"
    elif rms_mean <= 0.12:
        energy_label = "Balanced"
    else:
        energy_label = "Strong / High Energy"

    # 5. Pause Events
    pause_events = []
    if len(non_silent_intervals) > 1:
        for idx in range(1, len(non_silent_intervals)):
            gap_start = non_silent_intervals[idx - 1][1] / sr
            gap_end = non_silent_intervals[idx][0] / sr
            gap_dur = gap_end - gap_start
            if gap_dur >= 0.35:
                pause_events.append({
                    "startSec": round(float(gap_start), 2),
                    "durationSec": round(float(gap_dur), 2),
                    "isLong": bool(gap_dur >= 1.2),
                })
    pause_events_sorted = sorted(pause_events, key=lambda x: x["durationSec"], reverse=True)[:12]

    # 6. Waveform envelope preview (48 bars)
    chunks = np.array_split(rms, min(48, len(rms)))
    max_env = float(np.max(rms)) if np.max(rms) > 0 else 1.0
    waveform_bars = [round(float(np.mean(c) / max_env), 3) for c in chunks if len(c) > 0]

    dynamic_range_db = float(np.percentile(rms_db, 95) - np.percentile(rms_db, 10))
    audio_quality_label = "Good"
    if clipped_ratio > 0.02:
        audio_quality_label = "Clipping Detected"
    elif rms_mean < 0.012:
        audio_quality_label = "Low Volume"

    return {
        "measured": True,
        "durationSeconds": round(duration, 2),
        "speakingDurationSeconds": round(speaking_duration, 2),
        "silenceDurationSeconds": round(max(0.0, duration - speaking_duration), 2),
        "speechRatio": round(speech_ratio, 3),
        "pauseCount": len(pause_durations),
        "longPauseCount": len(long_pauses),
        "avgPauseDurationSeconds": round(avg_pause_duration, 2),
        "maxPauseDurationSeconds": round(max_pause_duration, 2),
        "pauseEvents": pause_events_sorted,
        "rmsEnergyMean": round(rms_mean, 5),
        "rmsEnergyStd": round(rms_std, 5),
        "rmsEnergyMax": round(rms_max, 5),
        "energyIndex": energy_index,
        "energyLabel": energy_label,
        "dynamicRangeDb": round(dynamic_range_db, 1),
        "volumeConsistencyScore": volume_consistency,
        "pitchMeanHz": round(pitch_mean_hz, 1) if pitch_mean_hz is not None else None,
        "pitchStdHz": round(pitch_std_hz, 1) if pitch_std_hz is not None else None,
        "pitchRangeHz": round(pitch_range_hz, 1) if pitch_range_hz is not None else None,
        "pitchVariationLabel": pitch_variation_label,
        "pitchScore": pitch_score,
        "rhythmScore": rhythm_score,
        "clippedRatio": round(clipped_ratio, 4),
        "audioQualityLabel": audio_quality_label,
        "waveformBars": waveform_bars,
    }
