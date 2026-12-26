import re
from collections import Counter
from typing import Any, Dict, List, Optional
from backend.app.config.settings import settings

# Filler word & multi-word hesitation lexicons
FILLER_WORDS = {
    "um", "uh", "er", "ah", "hmm", "like", "actually", "basically",
    "literally", "honestly", "totally", "stuff", "whatever",
}
FILLER_PHRASES = [
    "you know", "y'know", "i mean", "kind of", "sort of", "you see", "at the end of the day",
]

# Basic / overused vague words mapped to stronger contextual alternatives
BASIC_TO_ADVANCED_MAP: Dict[str, List[str]] = {
    "good": ["effective", "strong", "compelling", "valuable"],
    "bad": ["ineffective", "challenging", "concerning", "suboptimal"],
    "big": ["substantial", "significant", "considerable", "major"],
    "small": ["modest", "concise", "targeted", "minor"],
    "very": ["particularly", "exceptionally", "notably", "highly"],
    "really": ["genuinely", "significantly", "consistently", "clearly"],
    "thing": ["aspect", "element", "factor", "initiative"],
    "things": ["aspects", "priorities", "factors", "details"],
    "stuff": ["materials", "responsibilities", "details", "topics"],
    "nice": ["thoughtful", "engaging", "polished", "impressive"],
    "hard": ["challenging", "demanding", "complex", "rigorous"],
    "easy": ["straightforward", "accessible", "manageable", "seamless"],
    "help": ["support", "enable", "streamline", "facilitate"],
    "make": ["develop", "build", "create", "establish"],
    "get": ["achieve", "acquire", "obtain", "secure"],
    "important": ["critical", "essential", "pivotal", "vital"],
    "lot": ["substantial amount", "wide range", "significant share"],
}

# Common high-register / professional vocabulary indicators
ADVANCED_VOCAB_MARKERS = {
    "consequently", "furthermore", "however", "therefore", "specifically",
    "collaborate", "collaboration", "prioritize", "prioritized", "implement",
    "implemented", "architecture", "optimization", "strategy", "strategic",
    "evaluate", "evaluation", "perspective", "framework", "methodology",
    "significant", "substantial", "articulate", "concise", "transparent",
    "measurable", "accountability", "resilience", "initiative", "stakeholder",
    "deliverable", "outcome", "scalable", "efficient", "systematic",
    "demonstrate", "demonstrated", "facilitate", "mitigate", "synthesize",
    "nuanced", "compelling", "coherent", "structured", "innovative",
    "transform", "accelerate", "benchmark", "diagnose", "consensus",
    "align", "alignment", "impactful", "comprehensive", "sustainable",
}

STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "else", "when", "at",
    "by", "for", "with", "about", "against", "between", "into", "through",
    "during", "before", "after", "above", "below", "to", "from", "up", "down",
    "in", "out", "on", "off", "over", "under", "again", "further", "once",
    "here", "there", "where", "why", "how", "all", "any", "both", "each",
    "few", "more", "most", "other", "some", "such", "no", "nor", "not", "only",
    "own", "same", "so", "than", "too", "very", "can", "will", "just", "should",
    "now", "of", "is", "are", "was", "were", "be", "been", "being", "have",
    "has", "had", "do", "does", "did", "i", "me", "my", "we", "our", "you",
    "your", "he", "him", "his", "she", "her", "it", "its", "they", "them",
    "their", "that", "this", "these", "those", "as",
}

# Lightweight deterministic grammar checks (explainable rule patterns, not LLM guesses)
GRAMMAR_PATTERNS: List[tuple[re.Pattern, str, str]] = [
    (re.compile(r"\b(i)\s+am\s+agree\b", re.I), "Avoid 'am agree'; say 'I agree'.", "I agree"),
    (re.compile(r"\bmore\s+(better|easier|harder|faster|slower|bigger|smaller)\b", re.I), "Double comparative detected (e.g., 'more better').", "Use just one comparative word"),
    (re.compile(r"\b(don't|doesn't|didn't)\s+never\b", re.I), "Double negative may reduce clarity.", "Use 'ever' instead of 'never'"),
    (re.compile(r"\bcould\s+of\b|\bshould\s+of\b|\bwould\s+of\b", re.I), "Non-standard phrasing ('could/should/would of').", "Use 'could have / should have / would have'"),
    (re.compile(r"\b(he|she|it)\s+don't\b", re.I), "Subject-verb agreement issue ('he/she/it don't').", "Use 'doesn't'"),
    (re.compile(r"\b(they|we|you)\s+was\b", re.I), "Subject-verb agreement issue ('they/we/you was').", "Use 'were'"),
    (re.compile(r"\bthere\s+is\s+(many|several|multiple|lots\s+of)\b", re.I), "Plural noun phrase paired with 'there is'.", "Use 'there are'"),
    (re.compile(r"\ba\s+([aeiou][a-z]{2,})\b", re.I), "Possible article mismatch ('a' before vowel sound).", "Consider 'an' where appropriate"),
    (re.compile(r"\b(i)\b"), "Lowercase pronoun 'i' in transcript.", "Capitalize 'I'"),
]

# Known English article exceptions where 'a' before a vowel letter is actually correct
ARTICLE_EXCEPTIONS = {
    "user", "users", "unique", "unit", "units", "university", "universal",
    "useful", "usual", "one", "once", "european", "union", "united", "uniform",
}


def clean_and_tokenize(text: str) -> List[str]:
    clean_text = re.sub(r"[^\w\s']", " ", text.lower())
    return [w.strip("'") for w in clean_text.split() if w.strip("'")]


def split_sentences(text: str) -> List[str]:
    raw = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if s.strip()]
    if not raw and text.strip():
        return [text.strip()]
    return raw


def count_fillers(transcript: str, words: List[str]) -> Dict[str, Any]:
    """Counts exact single-word fillers and word-boundary-safe multi-word filler phrases."""
    lower_text = transcript.lower()
    breakdown: Counter[str] = Counter()

    for w in words:
        if w in FILLER_WORDS:
            breakdown[w] += 1

    for phrase in FILLER_PHRASES:
        matches = re.findall(rf"\b{re.escape(phrase)}\b", lower_text)
        if matches:
            breakdown[phrase] += len(matches)

    total = sum(breakdown.values())
    return {
        "total": total,
        "ratio": round(total / max(1, len(words)), 4),
        "breakdown": dict(breakdown.most_common(10)),
    }


def detect_repeated_words_and_phrases(words: List[str]) -> Dict[str, Any]:
    consecutive_repeats: List[str] = []
    for i in range(len(words) - 1):
        if words[i] == words[i + 1] and len(words[i]) > 1:
            consecutive_repeats.append(f"{words[i]} {words[i + 1]}")

    # Detect repeated 2-word and 3-word phrases (excluding pure stopword bigrams)
    phrase_counts: Counter[str] = Counter()
    for n in (2, 3):
        for i in range(len(words) - n + 1):
            gram = words[i : i + n]
            if any(tok not in STOP_WORDS and len(tok) > 2 for tok in gram):
                phrase_counts[" ".join(gram)] += 1

    repeated_phrases = [
        {"phrase": phrase, "count": cnt}
        for phrase, cnt in phrase_counts.most_common(8)
        if cnt >= 2
    ]
    return {
        "consecutiveRepeats": consecutive_repeats[:10],
        "consecutiveCount": len(consecutive_repeats),
        "repeatedPhrases": repeated_phrases,
    }


def analyze_fluency(
    words: List[str],
    duration_seconds: float,
    filler_info: Dict[str, Any],
    repeat_info: Dict[str, Any],
    acoustic: Dict[str, Any],
) -> Dict[str, Any]:
    word_count = len(words)
    eff_duration = max(0.5, duration_seconds)
    wpm = round((word_count / eff_duration) * 60.0, 1)

    # Ideal conversational speaking pace: 115 - 155 WPM
    if 115 <= wpm <= 155:
        pace_score = 100
        pace_label = "Optimal"
    elif wpm < 115:
        pace_score = max(25, int(100 - (115 - wpm) * 1.1))
        pace_label = "Too Slow" if wpm < 90 else "Slightly Slow"
    else:
        pace_score = max(25, int(100 - (wpm - 155) * 1.0))
        pace_label = "Too Fast" if wpm > 185 else "Slightly Fast"

    # Filler penalty
    filler_rate_pct = filler_info["ratio"] * 100.0
    filler_penalty = min(40, int(filler_rate_pct * 4.5 + filler_info["total"] * 1.2))

    # Repetition & interruption penalty
    repeat_penalty = min(20, repeat_info["consecutiveCount"] * 6 + len(repeat_info["repeatedPhrases"]) * 2)

    # Pause & continuity penalty (only from real Librosa measurements)
    pause_count = int(acoustic.get("pauseCount", 0)) if acoustic.get("measured") else 0
    long_pause_count = int(acoustic.get("longPauseCount", 0)) if acoustic.get("measured") else 0
    speech_ratio = float(acoustic.get("speechRatio", 0.85)) if acoustic.get("measured") else None
    pause_penalty = min(25, long_pause_count * 7 + max(0, pause_count - 4) * 2)

    raw_score = pace_score - int(filler_penalty * 0.65) - int(repeat_penalty * 0.7) - int(pause_penalty * 0.6)
    if word_count < 8:
        # Short utterances shouldn't look artificially catastrophic; flag sample size
        raw_score = max(raw_score, 50)
    score = max(0, min(100, raw_score))

    continuity_score = None
    if speech_ratio is not None:
        continuity_score = int(max(20, min(100, speech_ratio * 115 - long_pause_count * 8)))

    return {
        "score": score,
        "wpm": int(round(wpm)),
        "paceLabel": pace_label,
        "paceScore": pace_score,
        "fillerCount": filler_info["total"],
        "fillerRatioPercent": round(filler_rate_pct, 2),
        "fillerBreakdown": filler_info["breakdown"],
        "repeatedWordsCount": repeat_info["consecutiveCount"],
        "consecutiveRepeats": repeat_info["consecutiveRepeats"],
        "repeatedPhrases": repeat_info["repeatedPhrases"],
        "pauseCount": pause_count,
        "longPauseCount": long_pause_count,
        "speechContinuityScore": continuity_score,
        "speechRatio": speech_ratio,
        "penalties": {
            "fillerPenalty": int(filler_penalty * 0.65),
            "repetitionPenalty": int(repeat_penalty * 0.7),
            "pausePenalty": int(pause_penalty * 0.6),
        },
        "explanation": (
            f"Pace measured at {int(round(wpm))} WPM ({pace_label}; ideal 115-155 WPM), "
            f"{filler_info['total']} filler word(s) ({round(filler_rate_pct, 1)}%), "
            f"and {long_pause_count} long pause(s)."
        ),
    }


def analyze_clarity_and_grammar(
    transcript: str,
    words: List[str],
    sentences: List[str],
    repeat_info: Dict[str, Any],
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    word_count = len(words)
    sentence_count = max(1, len(sentences))
    avg_sentence_len = word_count / sentence_count
    avg_word_len = sum(len(w) for w in words) / max(1, word_count)

    # Sentence-level clarity diagnostics
    sentence_feedback: List[Dict[str, Any]] = []
    run_on_count = 0
    fragment_count = 0
    verbose_count = 0

    for idx, sent in enumerate(sentences[:15]):
        s_words = clean_and_tokenize(sent)
        wc = len(s_words)
        issues: List[str] = []
        if wc > 28:
            run_on_count += 1
            issues.append("Very long sentence — consider splitting into two shorter points.")
        elif wc < 4 and word_count > 12:
            fragment_count += 1
            issues.append("Very brief fragment — add context for smoother flow.")
        if any(len(w) >= 14 for w in s_words):
            verbose_count += 1
            issues.append("Contains dense multi-syllable phrasing; verify it stays accessible.")
        sent_fillers = sum(1 for w in s_words if w in FILLER_WORDS)
        if sent_fillers >= 2:
            issues.append(f"Contains {sent_fillers} filler words; tighten phrasing.")
        if issues:
            sentence_feedback.append({
                "index": idx + 1,
                "sentence": sent[:220],
                "wordCount": wc,
                "issues": issues,
            })

    # Clarity deductions
    deductions = 0
    if avg_sentence_len > 22:
        deductions += min(28, int((avg_sentence_len - 22) * 1.8))
    elif avg_sentence_len < 7 and word_count > 12:
        deductions += min(18, int((7 - avg_sentence_len) * 2.5))
    if avg_word_len > 6.2:
        deductions += min(15, int((avg_word_len - 6.2) * 12))
    deductions += min(18, run_on_count * 7)
    deductions += min(12, repeat_info["consecutiveCount"] * 4)
    deductions += min(10, fragment_count * 3)

    clarity_score = max(0, min(100, 100 - deductions))

    # Grammar diagnostics (deterministic rule-based checks)
    grammar_issues: List[Dict[str, str]] = []
    for pattern, message, suggestion in GRAMMAR_PATTERNS:
        for match in pattern.finditer(transcript):
            # Filter out known article exceptions
            if pattern.pattern.startswith(r"\ba\s+("):
                next_word = match.group(1).lower()
                if next_word in ARTICLE_EXCEPTIONS:
                    continue
            grammar_issues.append({
                "matched": match.group(0),
                "issue": message,
                "suggestion": suggestion,
            })
            if len(grammar_issues) >= 12:
                break
        if len(grammar_issues) >= 12:
            break

    # Sentence capitalization & punctuation completeness check
    punct_issues = 0
    if word_count >= 15 and not re.search(r"[.!?]", transcript):
        punct_issues += 1
        grammar_issues.append({
            "matched": "(punctuation)",
            "issue": "Transcript lacks sentence boundary punctuation (may reflect continuous run-on phrasing).",
            "suggestion": "Pause briefly between complete ideas to mark sentence endings.",
        })

    # Compute deterministic grammar score
    unique_issue_count = len(grammar_issues)
    issue_density = unique_issue_count / max(1, sentence_count)
    grammar_deduction = min(55, unique_issue_count * 6 + int(issue_density * 8) + punct_issues * 4)
    grammar_score = max(30 if word_count >= 5 else 0, min(100, 100 - grammar_deduction))

    # Compute readability level (approximate Flesch-Kincaid style indicator)
    syllable_est = sum(max(1, len(re.findall(r"[aeiouy]+", w))) for w in words)
    readability_index = round(
        206.835 - 1.015 * avg_sentence_len - 84.6 * (syllable_est / max(1, word_count)), 1
    )

    clarity_data = {
        "score": clarity_score,
        "sentenceCount": sentence_count,
        "avgSentenceLength": round(avg_sentence_len, 1),
        "avgWordLength": round(avg_word_len, 2),
        "runOnSentenceCount": run_on_count,
        "fragmentCount": fragment_count,
        "readabilityIndex": readability_index,
        "sentenceFeedback": sentence_feedback[:8],
        "explanation": (
            f"{sentence_count} sentence(s) averaging {round(avg_sentence_len, 1)} words, "
            f"{run_on_count} run-on sentence(s), and {repeat_info['consecutiveCount']} immediate word repeat(s)."
        ),
    }

    grammar_data = {
        "score": grammar_score,
        "issueCount": unique_issue_count,
        "issues": grammar_issues[:10],
        "method": "Rule-based linguistic pattern check (augmented by AI coach when Gemini is configured).",
        "explanation": (
            f"Detected {unique_issue_count} deterministic grammar/structure pattern(s) across {sentence_count} sentence(s)."
        ),
    }

    return clarity_data, grammar_data


def analyze_vocabulary(words: List[str]) -> Dict[str, Any]:
    word_count = len(words)
    if word_count == 0:
        return {"score": 0, "uniqueCount": 0, "uniqueRatio": 0.0, "repeatedWords": [], "basicWords": [], "advancedWords": [], "suggestions": []}

    unique_words = set(words)
    ttr = len(unique_words) / word_count

    content_words = [w for w in words if w not in STOP_WORDS and len(w) > 2]
    content_counts = Counter(content_words)
    repeated_vocab = [
        {"word": w, "count": c}
        for w, c in content_counts.most_common(10)
        if c >= 3
    ]

    # Basic vs advanced identification
    basic_counts = Counter(w for w in words if w in BASIC_TO_ADVANCED_MAP)
    basic_words = [{"word": w, "count": c, "alternatives": BASIC_TO_ADVANCED_MAP[w]} for w, c in basic_counts.most_common(8)]
    advanced_words = sorted({w for w in words if w in ADVANCED_VOCAB_MARKERS or (len(w) >= 9 and w not in STOP_WORDS)})[:15]

    # Root-TTR (Guiraud-inspired) stabilizes diversity scoring across short and long speeches
    if word_count < 15:
        base_score = int(ttr * 95)
    else:
        guiraud = len(unique_words) / (word_count ** 0.5)
        base_score = int(min(100, (guiraud / 7.2) * 82 + min(18, len(advanced_words) * 3)))

    basic_penalty = min(14, sum(max(0, c - 1) for c in basic_counts.values()) * 2)
    repeat_penalty = min(15, len(repeated_vocab) * 3)
    score = max(0, min(100, base_score - basic_penalty - repeat_penalty))

    return {
        "score": score,
        "totalWords": word_count,
        "uniqueCount": len(unique_words),
        "uniqueRatio": round(ttr, 3),
        "uniqueRatioPercent": round(ttr * 100, 1),
        "lexicalDensity": round(len(content_words) / max(1, word_count), 3),
        "repeatedVocabulary": repeated_vocab,
        "basicWords": basic_words,
        "advancedWords": advanced_words,
        "explanation": (
            f"{len(unique_words)} unique words out of {word_count} ({round(ttr * 100, 1)}% ratio), "
            f"{len(advanced_words)} advanced/domain term(s), and {len(repeated_vocab)} frequently repeated term(s)."
        ),
    }


def analyze_delivery(acoustic: Dict[str, Any], fluency_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Computes Delivery score strictly from real Librosa acoustic features when available.
    Clearly marks transcript-only fallback if acoustic signal wasn't measurable.
    """
    if not acoustic.get("measured"):
        return {
            "score": None,
            "measured": False,
            "method": "Acoustic analysis unavailable for this input.",
            "explanation": acoustic.get("reason", "Audio waveform could not be analyzed."),
        }

    pitch_score = int(acoustic.get("pitchScore", 70))
    volume_score = int(acoustic.get("volumeConsistencyScore", 70))
    rhythm_score = int(acoustic.get("rhythmScore", 70))
    continuity_score = int(fluency_data.get("speechContinuityScore") or 75)
    energy_index = int(acoustic.get("energyIndex", 65))
    # Energy ideal range 35-90 (too quiet or constantly clipping lowers score)
    if 35 <= energy_index <= 90:
        energy_score = 92
    elif energy_index < 35:
        energy_score = max(40, int(energy_index * 2.2))
    else:
        energy_score = max(65, 100 - (energy_index - 90))

    if acoustic.get("clippedRatio", 0) > 0.02:
        energy_score = max(40, energy_score - 18)

    score = int(round(
        pitch_score * 0.25
        + volume_score * 0.25
        + rhythm_score * 0.20
        + continuity_score * 0.15
        + energy_score * 0.15
    ))
    score = max(0, min(100, score))

    return {
        "score": score,
        "measured": True,
        "pitchScore": pitch_score,
        "pitchVariationLabel": acoustic.get("pitchVariationLabel", "Unknown"),
        "pitchMeanHz": acoustic.get("pitchMeanHz"),
        "pitchRangeHz": acoustic.get("pitchRangeHz"),
        "volumeConsistencyScore": volume_score,
        "energyIndex": energy_index,
        "energyLabel": acoustic.get("energyLabel", "Balanced"),
        "rhythmScore": rhythm_score,
        "speechContinuityScore": continuity_score,
        "audioQualityLabel": acoustic.get("audioQualityLabel", "Good"),
        "method": "Direct audio signal processing via NumPy/SoundFile (RMS energy, FFT autocorrelation F0 pitch, silence segmentation; Librosa fallback for compressed formats).",
        "explanation": (
            f"Pitch profile: {acoustic.get('pitchVariationLabel', 'N/A')}, "
            f"volume consistency: {volume_score}/100, energy: {acoustic.get('energyLabel', 'N/A')}, "
            f"rhythm: {rhythm_score}/100."
        ),
    }


def analyze_pronunciation_proxy(
    transcript: str,
    words: List[str],
    acoustic: Dict[str, Any],
    segments: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Provides an honest ASR-based intelligibility & articulation indicator.
    Explicitly states that it is NOT phoneme-level forced alignment.
    """
    word_count = len(words)
    if word_count == 0:
        return {
            "available": False,
            "score": None,
            "isPhonemeLevel": False,
            "method": "No spoken tokens available for articulation assessment.",
            "flaggedWords": [],
        }

    # Look for ASR artifacts / garbled or suspiciously low-intelligibility tokens
    unknown_tokens = re.findall(r"\[[^\]]+\]|\([^)]*inaudible[^)]*\)|<unk>", transcript, re.I)
    repeated_char_tokens = [w for w in words if re.search(r"(.)\1{2,}", w)]
    complex_words = sorted({w for w in words if len(w) >= 10 and w.isalpha()})[:10]

    # Segment rate check (extreme burst or drag often correlates with slurring/unclear articulation)
    irregular_segments = 0
    if segments:
        for seg in segments:
            s_start, s_end = seg.get("startSec"), seg.get("endSec")
            if s_start is not None and s_end is not None and (s_end - s_start) > 0.5:
                seg_words = len(clean_and_tokenize(seg.get("text", "")))
                seg_wpm = (seg_words / (s_end - s_start)) * 60.0
                if seg_wpm > 220 or seg_wpm < 50:
                    irregular_segments += 1

    deductions = len(unknown_tokens) * 10 + len(repeated_char_tokens) * 4 + irregular_segments * 5
    if acoustic.get("measured") and acoustic.get("clippedRatio", 0) > 0.03:
        deductions += 8
    if acoustic.get("measured") and acoustic.get("energyIndex", 60) < 25:
        deductions += 6

    score = max(40, min(98, 92 - deductions))
    flagged = list(dict.fromkeys(repeated_char_tokens))[:6]

    return {
        "available": True,
        "score": score,
        "isPhonemeLevel": False,
        "method": (
            "ASR intelligibility proxy using Whisper transcription clarity, segment timing, "
            "and acoustic signal quality. Note: This is not phoneme-level forced alignment."
        ),
        "unknownMarkersCount": len(unknown_tokens),
        "irregularTimingSegments": irregular_segments,
        "complexWordsToVerify": complex_words,
        "flaggedWords": flagged,
        "explanation": (
            f"Estimated intelligibility is {score}/100 based on clean ASR decoding "
            f"({len(unknown_tokens)} unclear marker(s), {irregular_segments} rushed/dragged segment(s))."
        ),
    }


def identify_weaknesses(
    fluency: Dict[str, Any],
    clarity: Dict[str, Any],
    vocabulary: Dict[str, Any],
    delivery: Dict[str, Any],
    grammar: Dict[str, Any],
) -> List[str]:
    tags: List[str] = []
    if fluency["fillerRatioPercent"] >= 3.0 or fluency["fillerCount"] >= 4:
        tags.append("filler_words")
    if fluency["wpm"] > 165:
        tags.append("speaking_too_fast")
    elif fluency["wpm"] < 105:
        tags.append("speaking_too_slow")
    if fluency["longPauseCount"] >= 2:
        tags.append("long_pauses")
    if fluency["repeatedWordsCount"] >= 2 or len(fluency["repeatedPhrases"]) >= 2:
        tags.append("repetition")
    if clarity["runOnSentenceCount"] >= 1 or clarity["avgSentenceLength"] > 24:
        tags.append("run_on_sentences")
    if clarity["score"] < 70:
        tags.append("clarity")
    if vocabulary["score"] < 70 or len(vocabulary["basicWords"]) >= 3:
        tags.append("vocabulary_diversity")
    if delivery.get("measured") and delivery.get("pitchVariationLabel") == "Monotone":
        tags.append("monotone_delivery")
    if delivery.get("measured") and (delivery.get("volumeConsistencyScore") or 100) < 65:
        tags.append("volume_inconsistency")
    if grammar["issueCount"] >= 2 or grammar["score"] < 75:
        tags.append("grammar_structure")
    return tags


def determine_performance_category(overall_score: int) -> str:
    if overall_score >= 90:
        return "Excellent"
    if overall_score >= 75:
        return "Good"
    if overall_score >= 60:
        return "Average"
    return "Needs Improvement"


def score_speech(
    transcript: str,
    duration_seconds: float,
    acoustic: Optional[Dict[str, Any]] = None,
    segments: Optional[List[Dict[str, Any]]] = None,
    weights_override: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Deterministic, explainable 5-pillar speech scoring engine.
    Distinguishes measured acoustic/linguistic metrics from AI-generated qualitative coaching.
    """
    acoustic_data = acoustic or {"measured": False, "reason": "No acoustic waveform provided."}
    weights = weights_override or settings.scoring_weights

    if not transcript or not transcript.strip():
        return {
            "fluency": 0,
            "clarity": 0,
            "vocabulary": 0,
            "delivery": 0,
            "grammar": 0,
            "confidence": 0,
            "pronunciation": None,
            "overall": 0,
            "category": "Needs Improvement",
            "insufficientSpeech": True,
            "wordCount": 0,
            "wpm": 0,
            "fillerCount": 0,
            "pauseCount": 0,
            "weaknesses": ["insufficient_speech"],
            "metrics": {"weights": weights, "insufficientSpeech": True},
        }

    words = clean_and_tokenize(transcript)
    word_count = len(words)
    if word_count == 0:
        return {
            "fluency": 0,
            "clarity": 0,
            "vocabulary": 0,
            "delivery": 0,
            "grammar": 0,
            "confidence": 0,
            "pronunciation": None,
            "overall": 0,
            "category": "Needs Improvement",
            "insufficientSpeech": True,
            "wordCount": 0,
            "wpm": 0,
            "fillerCount": 0,
            "pauseCount": 0,
            "weaknesses": ["insufficient_speech"],
            "metrics": {"weights": weights, "insufficientSpeech": True},
        }

    sentences = split_sentences(transcript)
    filler_info = count_fillers(transcript, words)
    repeat_info = detect_repeated_words_and_phrases(words)

    eff_duration = max(0.5, float(duration_seconds or 0.0))
    fluency = analyze_fluency(words, eff_duration, filler_info, repeat_info, acoustic_data)
    clarity, grammar = analyze_clarity_and_grammar(transcript, words, sentences, repeat_info)
    vocabulary = analyze_vocabulary(words)
    delivery = analyze_delivery(acoustic_data, fluency)
    pronunciation = analyze_pronunciation_proxy(transcript, words, acoustic_data, segments)

    # Re-normalize weights cleanly if delivery acoustic data isn't available
    active_scores = {
        "fluency": fluency["score"],
        "clarity": clarity["score"],
        "vocabulary": vocabulary["score"],
        "grammar": grammar["score"],
    }
    active_weights = {k: weights.get(k, 0.2) for k in active_scores}
    if delivery.get("measured") and delivery.get("score") is not None:
        active_scores["delivery"] = delivery["score"]
        active_weights["delivery"] = weights.get("delivery", 0.22)

    w_sum = sum(active_weights.values()) or 1.0
    normalized_weights = {k: round(v / w_sum, 4) for k, v in active_weights.items()}

    weighted_total = sum(active_scores[k] * normalized_weights[k] for k in active_scores)
    overall = int(max(0, min(100, round(weighted_total))))
    insufficient_speech = word_count < 12 or eff_duration < 3.0

    # Legacy confidence alias derived deterministically from delivery/hesitation control
    confidence_alias = int(
        round(
            (delivery["score"] if delivery.get("measured") and delivery.get("score") is not None else fluency["score"]) * 0.55
            + max(0, 100 - fluency["fillerRatioPercent"] * 6) * 0.45
        )
    )

    weaknesses = identify_weaknesses(fluency, clarity, vocabulary, delivery, grammar)

    return {
        "fluency": fluency["score"],
        "clarity": clarity["score"],
        "vocabulary": vocabulary["score"],
        "delivery": delivery["score"] if delivery.get("score") is not None else 0,
        "grammar": grammar["score"],
        "confidence": max(0, min(100, confidence_alias)),
        "pronunciation": pronunciation.get("score"),
        "overall": overall,
        "category": determine_performance_category(overall),
        "insufficientSpeech": insufficient_speech,
        "wordCount": word_count,
        "wpm": fluency["wpm"],
        "fillerCount": fluency["fillerCount"],
        "pauseCount": fluency["pauseCount"],
        "weaknesses": weaknesses,
        "metrics": {
            "weights": normalized_weights,
            "configuredWeights": weights,
            "insufficientSpeech": insufficient_speech,
            "shortRecordingNote": (
                "Short sample detected (<12 words or <3s). Record 20-60 seconds for more reliable trends."
                if insufficient_speech
                else None
            ),
            "calculationSummary": (
                " + ".join(f"{k.title()} ({int(round(normalized_weights[k]*100))}%)" for k in active_scores)
                + f" = {overall}/100"
            ),
            "fluency": fluency,
            "clarity": clarity,
            "vocabulary": vocabulary,
            "delivery": delivery,
            "grammar": grammar,
            "pronunciation": pronunciation,
        },
    }


def score_transcript(transcript: str, duration_seconds: float) -> Dict[str, Any]:
    """Backwards-compatible wrapper for legacy callers."""
    return score_speech(transcript=transcript, duration_seconds=duration_seconds)
