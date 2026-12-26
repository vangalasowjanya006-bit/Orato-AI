from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from backend.app.models.evaluation import (
    DailyPracticeCompletionModel,
    EvaluationModel,
    PracticeGoalModel,
)
from backend.app.services.analytics import WEAKNESS_LABELS

TARGETED_EXERCISES: Dict[str, Dict[str, str]] = {
    "filler_words": {
        "title": "Zero-Filler 45-Second Sprint",
        "mode": "daily",
        "duration": "45s",
        "description": "Answer a familiar topic and substitute every urge to say 'um', 'uh', or 'like' with a calm silent breath.",
    },
    "speaking_too_fast": {
        "title": "Metronome Pause Drill",
        "mode": "presentation",
        "duration": "60s",
        "description": "Pause for one full beat at every sentence ending to pull your speaking pace into the 120-145 WPM sweet spot.",
    },
    "speaking_too_slow": {
        "title": "Bullet-Prompt Fluency Run",
        "mode": "daily",
        "duration": "60s",
        "description": "Jot down three 2-word keywords and speak continuously without stopping to draft full sentences mid-thought.",
    },
    "long_pauses": {
        "title": "Smooth Transition Exercise",
        "mode": "interview",
        "duration": "75s",
        "description": "Practice linking ideas with crisp bridges ('First', 'As a result', 'To summarize') to cut mid-sentence freezes.",
    },
    "repetition": {
        "title": "One-Thought-Once Drill",
        "mode": "daily",
        "duration": "60s",
        "description": "Record a 60-second explanation, spot any word repeated 3+ times, and immediately re-record using varied phrasing.",
    },
    "run_on_sentences": {
        "title": "Short-Sentence Executive Drill",
        "mode": "presentation",
        "duration": "60s",
        "description": "Keep every sentence under 18 words. State one claim, pause, then state the supporting detail.",
    },
    "clarity": {
        "title": "Headline-First Briefing",
        "mode": "presentation",
        "duration": "60s",
        "description": "Open with a 10-word summary sentence before giving any background context.",
    },
    "vocabulary_diversity": {
        "title": "Precision Word Swap",
        "mode": "daily",
        "duration": "60s",
        "description": "Pick one topic and ban 'good', 'bad', 'thing', 'very', and 'really' during your recording.",
    },
    "monotone_delivery": {
        "title": "Key-Word Inflection Practice",
        "mode": "presentation",
        "duration": "60s",
        "description": "Highlight the most important verb or metric in each sentence using slightly stronger pitch and energy.",
    },
    "volume_inconsistency": {
        "title": "Steady Projection Warm-Up",
        "mode": "free_speech",
        "duration": "45s",
        "description": "Maintain consistent distance from your microphone and breathe from the diaphragm before longer sentences.",
    },
    "grammar_structure": {
        "title": "STAR Structure Rehearsal",
        "mode": "interview",
        "duration": "90s",
        "description": "Answer an interview prompt using crisp past-tense action verbs and complete subject-verb sentences.",
    },
}


def compute_learning_progress(
    evaluations: List[EvaluationModel],
    goals: List[PracticeGoalModel],
    daily_completions: List[DailyPracticeCompletionModel],
) -> Dict[str, Any]:
    """
    Derives recurring weaknesses, improvement trends, streak, targeted exercises,
    and goal status strictly from stored database records.
    """
    total = len(evaluations)
    ordered = sorted(evaluations, key=lambda e: e.created_at or datetime.min)

    # Calculate active daily streak from completed daily practices + evaluations
    practice_dates = {
        e.created_at.date() for e in ordered if e.created_at
    } | {
        datetime.fromisoformat(c.practice_date).date()
        for c in daily_completions
        if c.practice_date
    }
    streak = 0
    cursor = datetime.now(timezone.utc).date()
    if cursor not in practice_dates and (cursor - timedelta(days=1)) in practice_dates:
        cursor = cursor - timedelta(days=1)
    while cursor in practice_dates:
        streak += 1
        cursor = cursor - timedelta(days=1)

    if total == 0:
        return {
            "totalEvaluations": 0,
            "currentStreakDays": streak,
            "dailyCompletedCount": len(daily_completions),
            "recurringWeaknesses": [],
            "metricComparisons": [],
            "recommendedExercises": [],
            "suggestedGoals": [],
            "goals": [g.to_dict() for g in goals],
            "recentComparisons": None,
            "hasSufficientHistory": False,
        }

    # Count recurring weaknesses across latest 15 evaluations
    recent_window = ordered[-15:]
    w_counter: Counter[str] = Counter()
    for e in recent_window:
        tags = e.weaknesses
        if tags:
            for t in tags:
                if t != "insufficient_speech":
                    w_counter[t] += 1
        else:
            if (e.filler_word_count or 0) >= 4:
                w_counter["filler_words"] += 1
            if (e.fluency_score or 0) < 70:
                w_counter["speaking_too_fast" if (e.words_per_minute or 0) > 155 else "speaking_too_slow"] += 1
            if (e.clarity_score or 0) < 70:
                w_counter["clarity"] += 1
            if (e.vocabulary_score or 0) < 70:
                w_counter["vocabulary_diversity"] += 1

    recurring = [
        {
            "key": k,
            "label": WEAKNESS_LABELS.get(k, k.replace("_", " ").title()),
            "occurrences": c,
            "ratePercent": round((c / len(recent_window)) * 100, 1),
        }
        for k, c in w_counter.most_common(6)
    ]

    # Recommended exercises mapped directly from actual top weaknesses
    recommended_exercises = []
    for item in recurring[:4]:
        ex = TARGETED_EXERCISES.get(item["key"])
        if ex:
            recommended_exercises.append({
                "weaknessKey": item["key"],
                "weaknessLabel": item["label"],
                "occurrences": item["occurrences"],
                **ex,
            })

    # Recent vs previous comparison (up to last 5 vs prior 5)
    metric_defs = [
        ("overall", "Overall", lambda e: int(e.overall_score or 0)),
        ("fluency", "Fluency", lambda e: int(e.fluency_score or 0)),
        ("clarity", "Clarity", lambda e: int(e.clarity_score or 0)),
        ("vocabulary", "Vocabulary", lambda e: int(e.vocabulary_score or 0)),
        ("delivery", "Delivery", lambda e: int(e.delivery_score or e.confidence_score or 0)),
        ("grammar", "Grammar", lambda e: int(e.grammar_score or e.clarity_score or 0)),
    ]

    def avg_metric(items, fn):
        return round(sum(fn(x) for x in items) / len(items), 1) if items else 0.0

    has_comparison = total >= 2
    if total >= 6:
        mid = max(1, len(ordered[-10:]) // 2)
        window = ordered[-10:]
        prev_slice = window[:mid]
        recent_slice = window[mid:]
        comparison_label = f"Last {len(recent_slice)} vs prior {len(prev_slice)} evaluations"
    elif total >= 2:
        prev_slice = ordered[:-1]
        recent_slice = ordered[-1:]
        comparison_label = "Latest evaluation vs previous average"
    else:
        prev_slice = []
        recent_slice = ordered
        comparison_label = "Complete at least 2 evaluations to compare trends"

    metric_comparisons = []
    current_avgs: Dict[str, float] = {}
    for key, label, fn in metric_defs:
        rec_val = avg_metric(recent_slice, fn)
        prev_val = avg_metric(prev_slice, fn) if has_comparison else None
        delta = round(rec_val - prev_val, 1) if prev_val is not None else None
        current_avgs[key] = avg_metric(ordered[-5:], fn)
        metric_comparisons.append({
            "metric": key,
            "label": label,
            "recentAvg": rec_val,
            "previousAvg": prev_val,
            "delta": delta,
        })

    # Average fillers for goal evaluation
    current_avgs["fillers"] = round(sum(int(e.filler_word_count or 0) for e in ordered[-5:]) / min(5, total), 1)

    # Refresh goal current values dynamically (read-only snapshot)
    goals_payload = []
    for g in goals:
        gd = g.to_dict()
        curr = current_avgs.get(g.metric)
        if curr is not None:
            gd["currentValue"] = curr
            if g.metric == "fillers":
                gd["progressPercent"] = int(max(0, min(100, ((max(0.1, (g.baseline_value or curr + 2)) - curr) / max(0.1, (g.baseline_value or curr + 2) - g.target_value)) * 100)))
                gd["achieved"] = curr <= g.target_value
            else:
                base = g.baseline_value if g.baseline_value is not None else max(0.0, g.target_value - 20)
                span = max(1.0, g.target_value - base)
                gd["progressPercent"] = int(max(0, min(100, ((curr - base) / span) * 100)))
                gd["achieved"] = curr >= g.target_value
        else:
            gd["progressPercent"] = 0
            gd["achieved"] = False
        goals_payload.append(gd)

    # Suggest personalized goals based on actual lowest metrics
    existing_metrics = {g.metric for g in goals if g.status == "active"}
    suggested_goals = []
    lowest = sorted(
        [(k, current_avgs[k]) for k in ("fluency", "clarity", "vocabulary", "delivery", "grammar")],
        key=lambda x: x[1],
    )
    for m_key, m_val in lowest[:2]:
        if m_key not in existing_metrics and m_val < 90:
            target = int(min(95, max(70, round(m_val + 10))))
            suggested_goals.append({
                "title": f"Raise {m_key.title()} score to {target}",
                "metric": m_key,
                "baselineValue": m_val,
                "targetValue": float(target),
                "reason": f"Your recent {m_key} average is {m_val}/100 — one of your highest-leverage growth areas.",
            })
    if current_avgs["fillers"] >= 2.5 and "fillers" not in existing_metrics:
        suggested_goals.append({
            "title": "Keep filler words at 2 or fewer per session",
            "metric": "fillers",
            "baselineValue": current_avgs["fillers"],
            "targetValue": 2.0,
            "reason": f"You averaged {current_avgs['fillers']} filler words across your latest evaluations.",
        })

    return {
        "totalEvaluations": total,
        "currentStreakDays": streak,
        "dailyCompletedCount": len(daily_completions),
        "comparisonLabel": comparison_label,
        "hasSufficientHistory": has_comparison,
        "recurringWeaknesses": recurring,
        "metricComparisons": metric_comparisons,
        "recommendedExercises": recommended_exercises,
        "suggestedGoals": suggested_goals,
        "goals": goals_payload,
        "recentComparisons": {
            "label": comparison_label,
            "recentCount": len(recent_slice),
            "previousCount": len(prev_slice),
        },
        "recentDailyCompletions": [c.to_dict() for c in daily_completions[:14]],
    }
