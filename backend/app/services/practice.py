import hashlib
import random
import re
from datetime import date
from typing import Any, Dict, List, Optional

INTERVIEW_QUESTIONS: List[Dict[str, Any]] = [
    # HR Interview
    {
        "id": "hr_1",
        "category": "HR",
        "difficulty": "Foundational",
        "question": "Tell me about yourself and what led you to apply for this role.",
        "focus": "Structure your answer as Present → Past → Future in 60–90 seconds.",
        "suggestedDurationSeconds": 90,
        "keywords": ["experience", "role", "skills", "impact", "goal", "team", "growth"],
    },
    {
        "id": "hr_2",
        "category": "HR",
        "difficulty": "Intermediate",
        "question": "Describe a time you faced a conflict with a teammate and how you resolved it.",
        "focus": "Use the STAR method (Situation, Task, Action, Result) with a respectful outcome.",
        "suggestedDurationSeconds": 90,
        "keywords": ["situation", "listening", "resolved", "compromise", "team", "result", "learned"],
    },
    {
        "id": "hr_3",
        "category": "HR",
        "difficulty": "Intermediate",
        "question": "Tell me about a mistake you made at work or in a project and what you changed afterward.",
        "focus": "Show ownership, concrete corrective action, and measurable learning.",
        "suggestedDurationSeconds": 75,
        "keywords": ["mistake", "responsibility", "fixed", "process", "learned", "improved"],
    },
    {
        "id": "hr_4",
        "category": "HR",
        "difficulty": "Foundational",
        "question": "Where do you see your professional growth over the next two to three years?",
        "focus": "Connect realistic skill growth directly to value you can contribute.",
        "suggestedDurationSeconds": 60,
        "keywords": ["growth", "leadership", "skills", "contribute", "goals", "learn"],
    },
    # Technical Interview
    {
        "id": "tech_1",
        "category": "Technical",
        "difficulty": "Intermediate",
        "question": "Walk me through the architecture of a technical project you are proud of.",
        "focus": "Lead with the problem, explain key trade-offs, and highlight measurable impact.",
        "suggestedDurationSeconds": 120,
        "keywords": ["architecture", "problem", "design", "trade-off", "database", "api", "performance", "result"],
    },
    {
        "id": "tech_2",
        "category": "Technical",
        "difficulty": "Intermediate",
        "question": "How would you diagnose and fix a slow API endpoint in production?",
        "focus": "Move systematically from metrics and logs to database queries, caching, and verification.",
        "suggestedDurationSeconds": 90,
        "keywords": ["logs", "metrics", "latency", "database", "index", "cache", "profile", "monitor"],
    },
    {
        "id": "tech_3",
        "category": "Technical",
        "difficulty": "Foundational",
        "question": "Explain a complex technical concept from your field as if talking to a non-technical stakeholder.",
        "focus": "Use an everyday analogy, avoid unnecessary jargon, and tie back to business value.",
        "suggestedDurationSeconds": 75,
        "keywords": ["example", "analogy", "simply", "value", "user", "benefit"],
    },
    {
        "id": "tech_4",
        "category": "Technical",
        "difficulty": "Advanced",
        "question": "Describe a difficult technical trade-off you had to make under a tight deadline.",
        "focus": "Clearly state constraints, options evaluated, rationale, and follow-up debt plan.",
        "suggestedDurationSeconds": 90,
        "keywords": ["deadline", "option", "trade-off", "risk", "decision", "impact", "refactor"],
    },
    # General Communication
    {
        "id": "gen_1",
        "category": "General",
        "difficulty": "Foundational",
        "question": "Explain why good communication matters most during periods of rapid change.",
        "focus": "State one clear thesis, two supporting reasons, and a brief closing takeaway.",
        "suggestedDurationSeconds": 60,
        "keywords": ["clarity", "trust", "alignment", "change", "feedback", "team"],
    },
    {
        "id": "gen_2",
        "category": "General",
        "difficulty": "Intermediate",
        "question": "How do you prioritize multiple urgent requests when everything feels high priority?",
        "focus": "Describe a repeatable framework such as impact vs urgency and stakeholder communication.",
        "suggestedDurationSeconds": 75,
        "keywords": ["impact", "urgency", "stakeholder", "deadline", "communicate", "plan"],
    },
    {
        "id": "gen_3",
        "category": "General",
        "difficulty": "Intermediate",
        "question": "Pitch an idea that would save your team two hours every week.",
        "focus": "Highlight the current friction, the concrete solution, and the expected payoff.",
        "suggestedDurationSeconds": 60,
        "keywords": ["problem", "automate", "save", "time", "solution", "workflow"],
    },
]

PRESENTATION_TOPICS: List[Dict[str, Any]] = [
    {
        "id": "pres_1",
        "category": "Leadership",
        "title": "Leading a Team Through Uncertainty",
        "prompt": "Deliver a short executive briefing on how leaders maintain focus and morale when plans shift.",
        "suggestedDurationSeconds": 120,
    },
    {
        "id": "pres_2",
        "category": "Product",
        "title": "90-Second Product Pitch",
        "prompt": "Introduce a product or feature you love, explaining the problem it solves and why users adopt it.",
        "suggestedDurationSeconds": 90,
    },
    {
        "id": "pres_3",
        "category": "Technology",
        "title": "Responsible AI in Everyday Work",
        "prompt": "Present three practical guardrails teams should follow when deploying AI tools.",
        "suggestedDurationSeconds": 120,
    },
    {
        "id": "pres_4",
        "category": "Career",
        "title": "Lessons From My Best Project",
        "prompt": "Share a concise story of a successful project, focusing on collaboration and measurable outcomes.",
        "suggestedDurationSeconds": 120,
    },
    {
        "id": "pres_5",
        "category": "Strategy",
        "title": "Making Data Storytelling Persuasive",
        "prompt": "Explain how to turn raw numbers into a decision-ready presentation.",
        "suggestedDurationSeconds": 90,
    },
    {
        "id": "pres_6",
        "category": "Teamwork",
        "title": "Running Meetings People Actually Value",
        "prompt": "Outline the structure and habits that make a 30-minute meeting productive.",
        "suggestedDurationSeconds": 90,
    },
]

DAILY_TOPICS: List[Dict[str, Any]] = [
    {"id": "day_1", "category": "Storytelling", "title": "A Small Habit That Changed Your Routine", "prompt": "Describe one practical habit you adopted recently and how it affected your focus or energy.", "targetWeakness": "filler_words"},
    {"id": "day_2", "category": "Clarity", "title": "Explain Your Favorite App in 60 Seconds", "prompt": "Explain what your favorite app does and why someone else should try it, using crisp sentences.", "targetWeakness": "run_on_sentences"},
    {"id": "day_3", "category": "Persuasion", "title": "Should Teams Default to Async Updates?", "prompt": "Take a clear stance on async vs live status meetings and support it with two reasons.", "targetWeakness": "clarity"},
    {"id": "day_4", "category": "Vocabulary", "title": "What Makes a Great Mentor?", "prompt": "Share three qualities of an exceptional mentor without relying on vague words like 'good' or 'nice'.", "targetWeakness": "vocabulary_diversity"},
    {"id": "day_5", "category": "Pacing", "title": "Walking Someone Through a Recipe or Task", "prompt": "Give clear step-by-step instructions for a simple task at a calm, steady pace.", "targetWeakness": "speaking_too_fast"},
    {"id": "day_6", "category": "Delivery", "title": "An Idea That Excited You Recently", "prompt": "Talk about a book, article, or project that energized you — emphasize key moments vocally.", "targetWeakness": "monotone_delivery"},
    {"id": "day_7", "category": "Conciseness", "title": "The One Metric You Would Track", "prompt": "Imagine leading a small team. Name the single metric you would track weekly and explain why.", "targetWeakness": "repetition"},
    {"id": "day_8", "category": "Reflection", "title": "Turning Feedback Into Action", "prompt": "Recall a piece of constructive feedback you received and describe how you put it into practice.", "targetWeakness": "grammar_structure"},
    {"id": "day_9", "category": "Fluency", "title": "How You Recharge After a Demanding Week", "prompt": "Speak naturally about how you reset your energy, keeping transitions smooth and pauses intentional.", "targetWeakness": "long_pauses"},
    {"id": "day_10", "category": "Confidence", "title": "One Skill Everyone Should Learn", "prompt": "Convince an audience to spend 20 minutes a day learning a skill you find valuable.", "targetWeakness": "volume_inconsistency"},
    {"id": "day_11", "category": "Storytelling", "title": "A Moment That Taught You Patience", "prompt": "Tell a short story with a clear beginning, challenge, and takeaway lesson.", "targetWeakness": "speaking_too_slow"},
    {"id": "day_12", "category": "Clarity", "title": "Designing a Focused Morning", "prompt": "Describe the first hour of an ideal workday in three crisp steps.", "targetWeakness": "clarity"},
]


def get_interview_questions(category: Optional[str] = None) -> List[Dict[str, Any]]:
    if not category or category.lower() == "all":
        return INTERVIEW_QUESTIONS
    return [q for q in INTERVIEW_QUESTIONS if q["category"].lower() == category.lower()]


def get_presentation_topics() -> List[Dict[str, Any]]:
    return PRESENTATION_TOPICS


def get_daily_topic(
    mode: str = "daily",
    target_weaknesses: Optional[List[str]] = None,
    seed_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Returns either the deterministic topic of the day or a controlled random topic,
    prioritizing the user's recurring weaknesses when available.
    """
    pool = DAILY_TOPICS
    if target_weaknesses:
        matched = [t for t in DAILY_TOPICS if t.get("targetWeakness") in target_weaknesses]
        if matched:
            pool = matched

    if mode == "random":
        chosen = random.choice(pool)
    else:
        key = seed_override or date.today().isoformat()
        digest = int(hashlib.sha256(key.encode("utf-8")).hexdigest(), 16)
        chosen = pool[digest % len(pool)]

    return {
        **chosen,
        "practiceDate": date.today().isoformat(),
        "selectionReason": (
            f"Targeted to strengthen '{chosen['targetWeakness'].replace('_', ' ')}'"
            if target_weaknesses and pool is not DAILY_TOPICS
            else "Scheduled from curated daily speaking library"
        ),
    }


def evaluate_answer_content(
    transcript: str,
    practice_mode: str,
    prompt_text: Optional[str] = None,
    target_duration_seconds: Optional[int] = None,
    actual_duration_seconds: float = 0.0,
    expected_keywords: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Evaluates answer structure & content completeness SEPARATELY from spoken communication quality.
    Only returned for structured practice modes (interview, presentation, daily).
    """
    if practice_mode == "free_speech":
        return None

    lower = transcript.lower()
    words = re.findall(r"[a-zA-Z0-9']+", lower)
    wc = len(words)

    if practice_mode == "interview":
        has_situation = bool(re.search(r"\b(when|situation|context|project|team|role|time)\b", lower))
        has_action = bool(
            re.search(
                r"\b(i did|i built|i led|i worked|i fixed|i added|i profiled|i optimized|i designed|i created|"
                r"i implemented|i launched|i automated|i simplified|i migrated|i refactored|i investigated|"
                r"action|implemented|analyzed|resolved|created|designed|decided|coordinated|managed|"
                r"profiled|added|optimized|refactored|launched|simplified|automated|diagnosed|migrated)\b",
                lower,
            )
        )
        has_result = bool(re.search(r"\b(result|outcome|impact|reduced|increased|improved|saved|achieved|learned|delivered|percent|%|\d+)\b", lower))
        has_result_metric = bool(
            re.search(
                r"(?:\b\d+(?:\.\d+)?%|\b\d+(?:\.\d+)?\s*(?:hours|days|weeks|months|users|percent|ms|seconds|x)\b)",
                lower,
            )
        )

        kw_hits = []
        if expected_keywords:
            kw_hits = [k for k in expected_keywords if re.search(rf"\b{re.escape(k.lower())}\b", lower)]
        elif prompt_text:
            prompt_tokens = {
                w for w in re.findall(r"[a-zA-Z]{4,}", prompt_text.lower())
                if w not in {"about", "tell", "describe", "would", "could", "your", "that", "this", "with", "from", "have", "what", "when", "where"}
            }
            kw_hits = sorted(t for t in prompt_tokens if t in lower)[:6]

        completeness = "Complete"
        flags: List[str] = []
        if wc < 25:
            completeness = "Incomplete"
            flags.append("Response is very short (<25 words). Aim for 60-150 words for interview depth.")
        elif not has_action:
            completeness = "Partial"
            flags.append("Clarify the specific actions *you* personally took.")
        if not has_result:
            completeness = "Partial" if completeness == "Complete" else completeness
            flags.append("Missing clear outcome or takeaway at the end of your answer.")
        if not has_result_metric:
            flags.append("Consider adding a concrete metric (e.g., time saved, % improved, users impacted).")

        score = 35
        if has_situation:
            score += 18
        if has_action:
            score += 22
        if has_result:
            score += 15
        if has_result_metric:
            score += 10
        if wc < 20:
            score = min(score, 40)
        elif wc < 35:
            score = min(score, 62)

        return {
            "contentScore": max(0, min(100, score)),
            "mode": "interview",
            "completeness": completeness,
            "structureChecks": {
                "hasContext": has_situation,
                "hasAction": has_action,
                "hasResult": has_result,
                "hasResultMetric": has_result_metric,
            },
            "hasResultMetric": has_result_metric,
            "matchedKeywords": kw_hits,
            "feedback": flags or ["Solid interview structure with clear context, action, and result."],
            "note": "Answer-content score is evaluated separately from spoken communication score.",
        }

    if practice_mode == "presentation":
        has_opening = bool(re.search(r"\b(today|welcome|let's|first|agenda|going to talk|imagine|key question)\b", lower))
        has_signposting = bool(re.search(r"\b(first|second|third|next|additionally|however|therefore|finally|in addition|on the other hand)\b", lower))
        has_closing = bool(re.search(r"\b(in summary|to conclude|takeaway|thank you|next step|overall|in conclusion|remember)\b", lower))

        target = target_duration_seconds or 90
        dur_ratio = actual_duration_seconds / max(1, target)
        if 0.8 <= dur_ratio <= 1.2:
            timing_label = "On target"
            timing_pts = 25
        elif 0.55 <= dur_ratio < 0.8:
            timing_label = "Slightly short"
            timing_pts = 15
        elif dur_ratio > 1.2:
            timing_label = "Over target duration"
            timing_pts = 15
        else:
            timing_label = "Significantly short"
            timing_pts = 8

        score = 25 + (20 if has_opening else 0) + (15 if has_signposting else 0) + (15 if has_closing else 0) + timing_pts
        flags = []
        if not has_opening:
            flags.append("Add a strong opening hook or one-sentence agenda statement.")
        if not has_signposting:
            flags.append("Use verbal transitions ('First', 'Next', 'Finally') to guide your audience.")
        if not has_closing:
            flags.append("Close with a crisp takeaway or call to action.")
        if timing_label != "On target":
            flags.append(f"Duration pacing: {timing_label} ({round(actual_duration_seconds)}s vs {target}s target).")

        return {
            "contentScore": max(0, min(100, score)),
            "mode": "presentation",
            "timingLabel": timing_label,
            "targetDurationSeconds": target,
            "actualDurationSeconds": round(actual_duration_seconds, 1),
            "structureChecks": {
                "hasOpening": has_opening,
                "hasSignposting": has_signposting,
                "hasClosing": has_closing,
            },
            "feedback": flags or ["Well-structured presentation with clear opening, transitions, closing, and timing."],
            "note": "Presentation structure score is evaluated separately from spoken communication score.",
        }

    # Daily practice
    target = target_duration_seconds or 60
    dur_ratio = actual_duration_seconds / max(1, target)
    on_time = dur_ratio >= 0.65
    score = 50 + (25 if wc >= 35 else int(wc * 0.7)) + (25 if on_time else 10)
    flags = []
    if wc < 30:
        flags.append("Try extending your answer slightly with one concrete example.")
    if not on_time:
        flags.append(f"Aim closer to your {target}s daily speaking target (recorded {round(actual_duration_seconds)}s).")
    return {
        "contentScore": max(0, min(100, score)),
        "mode": "daily",
        "completedTargetDuration": on_time,
        "targetDurationSeconds": target,
        "actualDurationSeconds": round(actual_duration_seconds, 1),
        "feedback": flags or ["Completed daily speaking target with solid response depth."],
        "note": "Daily completion depth is tracked separately from your communication score.",
    }
