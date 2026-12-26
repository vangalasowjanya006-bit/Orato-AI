from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from backend.app.models.evaluation import EvaluationModel

WEAKNESS_LABELS: Dict[str, str] = {
    "filler_words": "Filler Words",
    "speaking_too_fast": "Fast Pace",
    "speaking_too_slow": "Slow Pace",
    "long_pauses": "Long Pauses",
    "repetition": "Repetition",
    "run_on_sentences": "Run-On Sentences",
    "clarity": "Clarity",
    "vocabulary_diversity": "Vocabulary Diversity",
    "monotone_delivery": "Monotone Delivery",
    "volume_inconsistency": "Volume Consistency",
    "grammar_structure": "Grammar & Structure",
    "insufficient_speech": "Short Sample",
}


def compute_analytics_summary(evaluations: List[EvaluationModel]) -> Dict[str, Any]:
    """
    Aggregates real analytics strictly from stored database evaluations.
    Returns clean empty structures when no evaluations exist.
    """
    total = len(evaluations)
    if total == 0:
        return {
            "totalEvaluations": 0,
            "avgOverall": 0.0,
            "bestScore": 0,
            "latestScore": 0,
            "totalSpeakingSeconds": 0.0,
            "avgFluency": 0.0,
            "avgClarity": 0.0,
            "avgVocabulary": 0.0,
            "avgDelivery": 0.0,
            "avgGrammar": 0.0,
            "avgWpm": 0.0,
            "avgFillers": 0.0,
            "modeBreakdown": [],
            "trends": [],
            "weaknessDistribution": [],
            "activityHistory": [],
            "recentEvaluations": [],
            "scoreDelta": None,
        }

    # Ensure chronological order (oldest -> newest)
    ordered = sorted(evaluations, key=lambda e: e.created_at or datetime.min)

    overall_scores = [int(e.overall_score or 0) for e in ordered]
    fluency_scores = [int(e.fluency_score or 0) for e in ordered]
    clarity_scores = [int(e.clarity_score or 0) for e in ordered]
    vocab_scores = [int(e.vocabulary_score or 0) for e in ordered]
    delivery_scores = [int(e.delivery_score or e.confidence_score or 0) for e in ordered]
    grammar_scores = [int(e.grammar_score or e.clarity_score or 0) for e in ordered]
    durations = [float(e.duration_seconds or 0.0) for e in ordered]
    wpms = [int(e.words_per_minute or 0) for e in ordered]
    fillers = [int(e.filler_word_count or 0) for e in ordered]

    # Mode breakdown
    mode_counts = Counter((e.practice_mode or "free_speech") for e in ordered)
    mode_labels = {
        "free_speech": "Free Speech",
        "interview": "Interview",
        "presentation": "Presentation",
        "daily": "Daily Practice",
    }
    mode_breakdown = [
        {"mode": mode, "label": mode_labels.get(mode, mode.title()), "count": count}
        for mode, count in mode_counts.most_common()
    ]

    # Time-series trend (latest 30 sessions chronologically)
    trend_slice = ordered[-30:]
    trends = [
        {
            "id": e.id,
            "label": e.created_at.strftime("%b %d") if e.created_at else f"#{idx + 1}",
            "fullDate": e.created_at.strftime("%b %d, %Y %I:%M %p") if e.created_at else "",
            "mode": e.practice_mode or "free_speech",
            "overall": int(e.overall_score or 0),
            "fluency": int(e.fluency_score or 0),
            "clarity": int(e.clarity_score or 0),
            "vocabulary": int(e.vocabulary_score or 0),
            "delivery": int(e.delivery_score or e.confidence_score or 0),
            "grammar": int(e.grammar_score or e.clarity_score or 0),
            "wpm": int(e.words_per_minute or 0),
            "fillers": int(e.filler_word_count or 0),
        }
        for idx, e in enumerate(trend_slice)
    ]

    # Weakness distribution from stored tags + derived score thresholds for legacy rows
    weakness_counter: Counter[str] = Counter()
    for e in ordered:
        tags = e.weaknesses
        if tags:
            for t in tags:
                weakness_counter[t] += 1
        else:
            if (e.filler_word_count or 0) >= 4:
                weakness_counter["filler_words"] += 1
            if (e.fluency_score or 0) < 70:
                weakness_counter["speaking_too_fast" if (e.words_per_minute or 0) > 155 else "speaking_too_slow"] += 1
            if (e.clarity_score or 0) < 70:
                weakness_counter["clarity"] += 1
            if (e.vocabulary_score or 0) < 70:
                weakness_counter["vocabulary_diversity"] += 1

    weakness_distribution = [
        {
            "key": k,
            "label": WEAKNESS_LABELS.get(k, k.replace("_", " ").title()),
            "count": c,
            "percent": round((c / total) * 100, 1),
        }
        for k, c in weakness_counter.most_common(8)
    ]

    # Activity history by day (last 30 days)
    by_day: Dict[str, List[int]] = defaultdict(list)
    for e in ordered:
        if e.created_at:
            day_key = e.created_at.strftime("%Y-%m-%d")
            by_day[day_key].append(int(e.overall_score or 0))

    today = datetime.now(timezone.utc).date()
    activity_history = []
    for offset in range(29, -1, -1):
        d = today - timedelta(days=offset)
        dk = d.isoformat()
        vals = by_day.get(dk, [])
        activity_history.append({
            "date": dk,
            "label": d.strftime("%b %d"),
            "sessions": len(vals),
            "avgScore": round(sum(vals) / len(vals), 1) if vals else 0,
        })

    # Score delta: latest vs previous
    score_delta = None
    if total >= 2:
        score_delta = overall_scores[-1] - overall_scores[-2]

    recent = [e.to_dict() for e in reversed(ordered[-6:])]

    return {
        "totalEvaluations": total,
        "avgOverall": round(sum(overall_scores) / total, 1),
        "bestScore": max(overall_scores),
        "latestScore": overall_scores[-1],
        "scoreDelta": score_delta,
        "totalSpeakingSeconds": round(sum(durations), 1),
        "avgFluency": round(sum(fluency_scores) / total, 1),
        "avgClarity": round(sum(clarity_scores) / total, 1),
        "avgVocabulary": round(sum(vocab_scores) / total, 1),
        "avgDelivery": round(sum(delivery_scores) / total, 1),
        "avgGrammar": round(sum(grammar_scores) / total, 1),
        "avgWpm": round(sum(wpms) / total, 1),
        "avgFillers": round(sum(fillers) / total, 1),
        "modeBreakdown": mode_breakdown,
        "trends": trends,
        "weaknessDistribution": weakness_distribution,
        "activityHistory": activity_history,
        "recentEvaluations": recent,
    }
