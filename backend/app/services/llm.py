import json
import logging
import os
import re
from typing import Any, Dict, List, Optional
import httpx
from pydantic import BaseModel, Field, ValidationError
from backend.app.config.settings import settings

logger = logging.getLogger(__name__)


class SentenceCorrection(BaseModel):
    original: str
    corrected: str
    reason: str


class VocabularyAlternative(BaseModel):
    word: str
    alternatives: List[str]
    context_tip: str = ""


class CoachingPayload(BaseModel):
    overall_assessment: str = Field(..., min_length=5)
    summary: str = Field(..., min_length=5)
    strengths: List[str] = Field(default_factory=list)
    improvements: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    sentence_corrections: List[SentenceCorrection] = Field(default_factory=list)
    vocabulary_alternatives: List[VocabularyAlternative] = Field(default_factory=list)
    natural_rewrites: List[str] = Field(default_factory=list)
    practice_recommendations: List[str] = Field(default_factory=list)


def get_gemini_api_key() -> Optional[str]:
    """Reads GEMINI_API_KEY strictly from settings/environment without hardcoded secrets."""
    raw = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY") or ""
    key = raw.strip().strip("\"'")
    if not key or key.lower() in {"your_gemini_api_key_here", "replace_with_your_gemini_api_key"}:
        return None
    return key


def build_grounded_fallback_feedback(
    transcript: str,
    scores: Dict[str, Any],
    metrics: Dict[str, Any],
    category: str,
    practice_mode: str = "free_speech",
    prompt_text: Optional[str] = None,
    content_feedback: Optional[Dict[str, Any]] = None,
    reason: str = "Gemini API key not configured",
) -> Dict[str, Any]:
    """
    Generates honest, transcript-grounded deterministic coaching feedback when Gemini is unavailable.
    Explicitly marked ai_source='fallback' so users always know the source.
    """
    fluency_m = metrics.get("fluency", {})
    clarity_m = metrics.get("clarity", {})
    vocab_m = metrics.get("vocabulary", {})
    delivery_m = metrics.get("delivery", {})
    grammar_m = metrics.get("grammar", {})

    strengths: List[str] = []
    improvements: List[str] = []
    suggestions: List[str] = []
    corrections: List[Dict[str, str]] = []
    vocab_alts: List[Dict[str, Any]] = []
    natural_rewrites: List[str] = []
    practice_recs: List[str] = []

    wpm = fluency_m.get("wpm", 0)
    fillers = fluency_m.get("fillerCount", 0)
    filler_breakdown = fluency_m.get("fillerBreakdown", {})
    word_count = vocab_m.get("totalWords", len(transcript.split()))

    # Grounded strengths
    if 115 <= wpm <= 155:
        strengths.append(f"Your speaking pace ({wpm} WPM) sits right inside the clear conversational band (115-155 WPM).")
    if fillers <= 1 and word_count >= 12:
        strengths.append(f"Very clean hesitation control with only {fillers} detected filler word(s).")
    if scores.get("clarity", 0) >= 80:
        strengths.append(
            f"Clear sentence phrasing averaging {clarity_m.get('avgSentenceLength', 0)} words per sentence."
        )
    if vocab_m.get("advancedWords"):
        sample_adv = ", ".join(vocab_m["advancedWords"][:3])
        strengths.append(f"Effective use of stronger vocabulary such as: {sample_adv}.")
    if delivery_m.get("measured") and delivery_m.get("pitchVariationLabel") == "Expressive":
        strengths.append("Expressive pitch variation helps keep listeners engaged.")
    if delivery_m.get("measured") and (delivery_m.get("volumeConsistencyScore") or 0) >= 80:
        strengths.append(f"Steady volume consistency ({delivery_m['volumeConsistencyScore']}/100) across your recording.")
    if not strengths:
        strengths.append(f"Completed a {word_count}-word sample ready for structured improvement tracking.")

    # Grounded weaknesses & suggestions
    if wpm > 155:
        improvements.append(f"Speaking pace is fast at {wpm} WPM; listeners may miss key takeaways.")
        suggestions.append("Add a brief half-second pause at the end of each key idea to pull pace closer to 130-145 WPM.")
        practice_recs.append("Pace Reset Drill: Re-record the same message while deliberately pausing at every period.")
    elif wpm < 115 and word_count >= 8:
        improvements.append(f"Speaking pace is slow at {wpm} WPM, which can reduce momentum.")
        suggestions.append("Outline 3 short bullet points before recording so transitions flow more naturally.")
        practice_recs.append("Momentum Drill: Deliver a 60-second summary targeting 120-135 WPM.")

    if fillers >= 2:
        top_fillers = ", ".join(f"'{k}' ({v}x)" for k, v in list(filler_breakdown.items())[:3])
        improvements.append(f"Detected {fillers} filler word(s): {top_fillers}.")
        suggestions.append("Replace filler words with a silent breath when collecting your thoughts.")
        practice_recs.append("Silent Pause Exercise: Answer a prompt for 45 seconds without using 'um', 'uh', or 'like'.")

    if fluency_m.get("longPauseCount", 0) >= 2:
        improvements.append(f"Recorded {fluency_m['longPauseCount']} long pause(s) exceeding 1.2 seconds.")
        suggestions.append("Prepare your opening and closing lines before starting so mid-speech hesitation drops.")

    if clarity_m.get("runOnSentenceCount", 0) >= 1:
        improvements.append(f"Found {clarity_m['runOnSentenceCount']} long run-on sentence(s) (>28 words).")
        suggestions.append("Break long ideas into Subject-Verb-Impact sentences of 12-18 words each.")
        for sf in clarity_m.get("sentenceFeedback", [])[:2]:
            if sf.get("wordCount", 0) > 28:
                corrections.append({
                    "original": sf["sentence"],
                    "corrected": "Split this point into two shorter sentences with a clear transition between them.",
                    "reason": "Long sentence reduces listener comprehension.",
                })

    if delivery_m.get("measured") and delivery_m.get("pitchVariationLabel") == "Monotone":
        improvements.append("Vocal pitch stayed relatively flat across the sample (monotone delivery).")
        suggestions.append("Emphasize the one most important keyword in each sentence with slight upward or downward inflection.")
        practice_recs.append("Vocal Emphasis Drill: Read two sentences aloud emphasizing key verbs and metrics.")

    if delivery_m.get("measured") and delivery_m.get("energyLabel") == "Soft / Low Energy":
        improvements.append("Audio signal energy was quite soft; projection could be stronger.")
        suggestions.append("Sit upright, move slightly closer to the mic, and project toward the back of the room.")

    # Grammar corrections directly from deterministic analyzer
    for g in grammar_m.get("issues", [])[:4]:
        corrections.append({
            "original": g.get("matched", ""),
            "corrected": g.get("suggestion", ""),
            "reason": g.get("issue", "Grammar check"),
        })
    if grammar_m.get("issueCount", 0) >= 2:
        improvements.append(f"Flagged {grammar_m['issueCount']} potential grammar or sentence-structure patterns.")

    # Vocabulary alternatives directly from detected basic words
    for bw in vocab_m.get("basicWords", [])[:5]:
        vocab_alts.append({
            "word": bw["word"],
            "alternatives": bw["alternatives"],
            "context_tip": f"Used {bw['count']} time(s); rotating in a more precise term boosts executive clarity.",
        })
    if vocab_m.get("repeatedVocabulary"):
        rep_terms = ", ".join(f"'{r['word']}' ({r['count']}x)" for r in vocab_m["repeatedVocabulary"][:3])
        improvements.append(f"Repeated content words detected: {rep_terms}.")
        suggestions.append("Use synonyms or concise pronouns to reduce repetition across consecutive sentences.")

    # Mode-specific recommendation
    if practice_mode == "interview" and content_feedback:
        if not content_feedback.get("hasResultMetric"):
            practice_recs.append("STAR Upgrade: Add a measurable result or concrete outcome to strengthen your interview answer.")
    elif practice_mode == "presentation":
        practice_recs.append("Opening Hook Practice: Try starting with a crisp one-sentence thesis before supporting details.")
    elif practice_mode == "daily":
        practice_recs.append("Consistency Habit: Complete another short daily prompt tomorrow focusing on your top improvement item.")

    if not practice_recs:
        practice_recs.append("Repeat this prompt once while applying the single suggestion above and compare your scores.")
    if not improvements:
        improvements.append("No major deterministic issues flagged; focus on adding expressive emphasis and concrete examples.")
    if not suggestions:
        suggestions.append("Keep practicing with varied prompts to sustain strong pacing and vocabulary diversity.")

    # Simple grounded rewrite example when fillers or run-ons exist
    cleaned_preview = re.sub(r"\b(um|uh|er|ah|hmm|like|basically|actually)\b,?\s*", "", transcript, flags=re.I)
    cleaned_preview = re.sub(r"\s{2,}", " ", cleaned_preview).strip()
    if cleaned_preview and cleaned_preview.lower() != transcript.strip().lower() and len(cleaned_preview) <= 320:
        natural_rewrites.append(cleaned_preview)

    summary = (
        f"Rule-based assessment ({reason}): Rated {category} across {word_count} words at {wpm} WPM "
        f"with {fillers} filler word(s). Review the specific metric breakdowns and targeted drills below."
    )
    if prompt_text:
        summary += " Prompt context was saved for your practice review."

    if reason.lower().startswith("gemini api key not configured"):
        notice = "Generated by local deterministic coaching rules because GEMINI_API_KEY is not configured."
    else:
        notice = f"Generated by local deterministic coaching rules ({reason}). Numeric scores remain deterministic."

    return {
        "ai_source": "fallback",
        "ai_notice": notice,
        "overall_assessment": summary,
        "summary": summary,
        "strengths": strengths[:5],
        "improvements": improvements[:5],
        "suggestions": suggestions[:5],
        "sentence_corrections": corrections[:5],
        "vocabulary_alternatives": vocab_alts[:6],
        "natural_rewrites": natural_rewrites[:3],
        "practice_recommendations": practice_recs[:4],
    }


def _extract_json_block(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    return match.group(0) if match else cleaned


async def generate_coach_feedback(
    transcript: str,
    scores: Dict[str, Any],
    category: str,
    metrics: Optional[Dict[str, Any]] = None,
    practice_mode: str = "free_speech",
    prompt_text: Optional[str] = None,
    content_feedback: Optional[Dict[str, Any]] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Calls Google Gemini API to generate structured, validated qualitative coaching feedback.
    Handles missing keys, rate limits (429), timeouts, network failures, and malformed JSON.
    """
    metrics_data = metrics or {}
    resolved_key = (api_key or "").strip().strip("\"'") if api_key else ""
    if not resolved_key or resolved_key.lower() in {"your_gemini_api_key_here", "replace_with_your_gemini_api_key"}:
        resolved_key = get_gemini_api_key() or ""

    if not resolved_key:
        logger.info("GEMINI_API_KEY is not configured; using grounded local fallback.")
        return build_grounded_fallback_feedback(
            transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
            reason="Gemini API key not configured",
        )

    fluency_m = metrics_data.get("fluency", {})
    clarity_m = metrics_data.get("clarity", {})
    vocab_m = metrics_data.get("vocabulary", {})
    delivery_m = metrics_data.get("delivery", {})
    grammar_m = metrics_data.get("grammar", {})

    mode_context = f"Practice Mode: {practice_mode}"
    if prompt_text:
        mode_context += f"\nPrompt/Topic: \"{prompt_text}\""

    prompt = f"""Executive speech coach. Analyze ONLY the transcript and metrics below. Do not invent quotes or alter scores.
{mode_context}
TRANSCRIPT: \"\"\"{transcript}\"\"\"
METRICS: overall={scores.get('overall',0)}({category}) fluency={scores.get('fluency',0)} wpm={fluency_m.get('wpm',0)} fillers={fluency_m.get('fillerCount',0)} {fluency_m.get('fillerBreakdown',{})} long_pauses={fluency_m.get('longPauseCount',0)} clarity={scores.get('clarity',0)} avg_sent={clarity_m.get('avgSentenceLength',0)} run_ons={clarity_m.get('runOnSentenceCount',0)} vocab={scores.get('vocabulary',0)} uniq={vocab_m.get('uniqueRatioPercent',0)}% basic={[b['word'] for b in vocab_m.get('basicWords',[])[:5]]} delivery={scores.get('delivery','N/A')} pitch={delivery_m.get('pitchVariationLabel','N/A')} energy={delivery_m.get('energyLabel','N/A')} vol={delivery_m.get('volumeConsistencyScore','N/A')} grammar={scores.get('grammar',0)} flags={grammar_m.get('issueCount',0)}

Return JSON only with keys: overall_assessment (2-3 sentences), summary (<=2 sentences), strengths (string[]), improvements (string[]), suggestions (string[]), sentence_corrections ({{original,corrected,reason}}[]), vocabulary_alternatives ({{word,alternatives[],context_tip}}[]), natural_rewrites (string[]), practice_recommendations (string[])."""

    model_name = settings.GEMINI_MODEL or "gemini-3-flash-preview"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": resolved_key,
    }
    gen_config: Dict[str, Any] = {
        "temperature": 0.35,
        "responseMimeType": "application/json",
    }
    if model_name.startswith("gemini-3"):
        # Suppress hidden reasoning tokens (benchmarked: 751 -> 0 thought tokens, faster structured JSON).
        gen_config["thinkingConfig"] = {"thinkingLevel": "minimal"}

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": gen_config,
    }

    try:
        async with httpx.AsyncClient(timeout=settings.GEMINI_TIMEOUT_SECONDS) as client:
            response = await client.post(url, headers=headers, json=payload)

        if response.status_code == 429:
            logger.warning("Gemini API rate limit reached (HTTP 429).")
            return build_grounded_fallback_feedback(
                transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
                reason="Gemini rate limit reached",
            )
        if response.status_code in {401, 403}:
            logger.warning("Gemini API authorization failed (HTTP %s).", response.status_code)
            return build_grounded_fallback_feedback(
                transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
                reason="Gemini API key rejected",
            )
        if response.status_code != 200:
            logger.warning("Gemini API returned HTTP %s.", response.status_code)
            return build_grounded_fallback_feedback(
                transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
                reason=f"Gemini service returned HTTP {response.status_code}",
            )

        res_data = response.json()
        candidates = res_data.get("candidates") or []
        if not candidates:
            return build_grounded_fallback_feedback(
                transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
                reason="Gemini returned no candidate response",
            )
        parts = candidates[0].get("content", {}).get("parts") or []
        if not parts:
            return build_grounded_fallback_feedback(
                transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
                reason="Gemini returned an empty response",
            )

        raw_text = str(parts[0].get("text", "")).strip()
        json_str = _extract_json_block(raw_text)
        parsed = json.loads(json_str)
        validated = CoachingPayload.model_validate(parsed)

        return {
            "ai_source": "gemini",
            "ai_notice": f"Qualitative coaching generated by Google Gemini ({model_name}). Numeric scores remain deterministic.",
            "overall_assessment": validated.overall_assessment,
            "summary": validated.summary,
            "strengths": validated.strengths[:6],
            "improvements": validated.improvements[:6],
            "suggestions": validated.suggestions[:6],
            "sentence_corrections": [c.model_dump() for c in validated.sentence_corrections[:6]],
            "vocabulary_alternatives": [v.model_dump() for v in validated.vocabulary_alternatives[:6]],
            "natural_rewrites": validated.natural_rewrites[:4],
            "practice_recommendations": validated.practice_recommendations[:5],
        }

    except httpx.TimeoutException:
        logger.warning("Gemini API request timed out after %.1fs.", settings.GEMINI_TIMEOUT_SECONDS)
        return build_grounded_fallback_feedback(
            transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
            reason="Gemini request timed out",
        )
    except (json.JSONDecodeError, ValidationError) as exc:
        logger.warning("Gemini response failed structured JSON validation: %s", exc)
        return build_grounded_fallback_feedback(
            transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
            reason="Gemini returned malformed structured output",
        )
    except httpx.RequestError as exc:
        logger.warning("Gemini network error: %s", exc)
        return build_grounded_fallback_feedback(
            transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
            reason="Network error reaching Gemini API",
        )
    except Exception as exc:
        logger.error("Unexpected Gemini service failure: %s", exc, exc_info=True)
        return build_grounded_fallback_feedback(
            transcript, scores, metrics_data, category, practice_mode, prompt_text, content_feedback,
            reason="Unexpected AI service error",
        )
