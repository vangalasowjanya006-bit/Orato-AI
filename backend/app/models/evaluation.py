import json
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, Boolean
from backend.app.database.session import Base


def utcnow_naive() -> datetime:
    """Returns naive UTC datetime compatible with existing SQLite DateTime columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _safe_json_loads(raw: str | None, default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


class UserModel(Base):
    """Registered user account or isolated demo workspace owner."""
    __tablename__ = "users"

    id = Column(String(50), primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow_naive, nullable=False)
    last_login_at = Column(DateTime, nullable=True)

    def to_safe_dict(self) -> dict:
        return {
            "id": self.id,
            "fullName": self.full_name,
            "email": self.email,
            "isDemo": bool(self.is_demo),
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "lastLoginAt": self.last_login_at.isoformat() if self.last_login_at else None,
        }


class AuthSessionModel(Base):
    """Tracks issued authentication tokens so logout revokes tokens immediately."""
    __tablename__ = "auth_sessions"

    jti = Column(String(64), primary_key=True, index=True)
    user_id = Column(String(50), index=True, nullable=False)
    created_at = Column(DateTime, default=utcnow_naive, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)


class EvaluationModel(Base):
    """
    Persistent record for any Orato AI speech evaluation across all four practice modes.
    Preserves full backwards compatibility with legacy v1 columns.
    """
    __tablename__ = "evaluations"

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), index=True, nullable=True)
    created_at = Column(DateTime, default=utcnow_naive, index=True)

    # Practice Mode & Prompt Context (v2)
    practice_mode = Column(String(40), default="free_speech", index=True)  # free_speech | interview | presentation | daily
    prompt_category = Column(String(60), nullable=True)  # e.g. HR, Technical, General, Leadership
    prompt_text = Column(Text, nullable=True)
    topic = Column(String(255), nullable=True)
    target_duration_seconds = Column(Integer, nullable=True)

    # Audio Properties
    audio_filename = Column(String(255), nullable=True)
    audio_filepath = Column(String(512), nullable=True)
    audio_retained = Column(Boolean, default=True)
    duration_seconds = Column(Float, default=0.0)
    word_count = Column(Integer, default=0)
    words_per_minute = Column(Integer, default=0)
    filler_word_count = Column(Integer, default=0)
    pause_count = Column(Integer, default=0)

    # Speech Transcript
    transcript = Column(Text, nullable=False)

    # Analytical Scores (0-100)
    overall_score = Column(Integer, default=0)
    fluency_score = Column(Integer, default=0)
    clarity_score = Column(Integer, default=0)
    vocabulary_score = Column(Integer, default=0)
    confidence_score = Column(Integer, default=0)  # Legacy alias aligned with delivery/hesitation
    delivery_score = Column(Integer, default=0)
    grammar_score = Column(Integer, default=0)
    pronunciation_score = Column(Integer, nullable=True)
    content_score = Column(Integer, nullable=True)  # Separate interview/topic content quality score

    # Detailed Structured JSON Payloads (v2)
    metrics_json = Column(Text, default="{}")          # Fluency, clarity, vocab, delivery, grammar, pronunciation, scoring weights
    acoustic_json = Column(Text, default="{}")         # Librosa acoustic measurements (pitch, RMS energy, pauses, rhythm)
    coaching_json = Column(Text, default="{}")         # Structured coaching (corrections, vocab upgrades, natural rewrites, exercises)
    content_feedback_json = Column(Text, default="{}") # Separate interview/presentation content feedback
    weaknesses_json = Column(Text, default="[]")       # Normalized recurring weakness tags for learning system
    ai_source = Column(String(40), default="fallback") # "gemini" | "fallback"

    # Legacy Qualitative Feedback Checkpoints (kept for compatibility)
    strengths_json = Column(Text, default="[]")
    improvements_json = Column(Text, default="[]")
    suggestions_json = Column(Text, default="[]")
    summary = Column(Text, default="")
    detected_language = Column(String(50), default="English")
    performance_category = Column(String(50), default="Needs Improvement")

    # Property accessors
    @property
    def strengths(self):
        return _safe_json_loads(self.strengths_json, [])

    @strengths.setter
    def strengths(self, value):
        self.strengths_json = json.dumps(value or [])

    @property
    def improvements(self):
        return _safe_json_loads(self.improvements_json, [])

    @improvements.setter
    def improvements(self, value):
        self.improvements_json = json.dumps(value or [])

    @property
    def suggestions(self):
        return _safe_json_loads(self.suggestions_json, [])

    @suggestions.setter
    def suggestions(self, value):
        self.suggestions_json = json.dumps(value or [])

    @property
    def metrics(self):
        return _safe_json_loads(self.metrics_json, {})

    @metrics.setter
    def metrics(self, value):
        self.metrics_json = json.dumps(value or {})

    @property
    def acoustic(self):
        return _safe_json_loads(self.acoustic_json, {})

    @acoustic.setter
    def acoustic(self, value):
        self.acoustic_json = json.dumps(value or {})

    @property
    def coaching(self):
        return _safe_json_loads(self.coaching_json, {})

    @coaching.setter
    def coaching(self, value):
        self.coaching_json = json.dumps(value or {})

    @property
    def content_feedback(self):
        return _safe_json_loads(self.content_feedback_json, {})

    @content_feedback.setter
    def content_feedback(self, value):
        self.content_feedback_json = json.dumps(value or {})

    @property
    def weaknesses(self):
        return _safe_json_loads(self.weaknesses_json, [])

    @weaknesses.setter
    def weaknesses(self, value):
        self.weaknesses_json = json.dumps(value or [])

    def to_dict(self, include_audio_available: bool | None = None) -> dict:
        import os
        audio_available = include_audio_available
        if audio_available is None:
            audio_available = bool(self.audio_retained and self.audio_filepath and os.path.exists(self.audio_filepath))

        # Backfill v2 scores gracefully for legacy rows
        delivery_val = self.delivery_score if (self.delivery_score or 0) > 0 else (self.confidence_score or 0)
        grammar_val = self.grammar_score if (self.grammar_score or 0) > 0 else (self.clarity_score or 0)
        metrics_data = self.metrics or {}
        acoustic_data = self.acoustic or {}
        coaching_data = self.coaching or {}

        # Derive honest ai_source for legacy rows
        ai_source = self.ai_source or "fallback"
        if self.summary and "temporarily unavailable" in self.summary.lower():
            ai_source = "fallback"

        return {
            "id": self.id,
            "date": self.created_at.strftime("%b %d, %Y, %I:%M %p") if self.created_at else "",
            "rawDate": self.created_at.isoformat() if self.created_at else "",
            "practiceMode": self.practice_mode or "free_speech",
            "promptCategory": self.prompt_category,
            "promptText": self.prompt_text,
            "topic": self.topic,
            "targetDurationSeconds": self.target_duration_seconds,
            "audioFilename": self.audio_filename,
            "audioAvailable": audio_available,
            "audioUrl": f"/api/v1/audio/{self.id}" if audio_available else None,
            "duration": round(float(self.duration_seconds or 0.0), 2),
            "wordCount": int(self.word_count or 0),
            "wpm": int(self.words_per_minute or 0),
            "fillerCount": int(self.filler_word_count or 0),
            "pauseCount": int(self.pause_count or 0),
            "transcript": self.transcript or "",
            "language": self.detected_language or "English",
            "performance_category": self.performance_category or "Needs Improvement",
            "aiSource": ai_source,
            "ai_notice": coaching_data.get("ai_notice", ""),
            "scores": {
                "overall": int(self.overall_score or 0),
                "fluency": int(self.fluency_score or 0),
                "clarity": int(self.clarity_score or 0),
                "vocabulary": int(self.vocabulary_score or 0),
                "delivery": int(delivery_val),
                "grammar": int(grammar_val),
                "confidence": int(self.confidence_score or delivery_val),
                "pronunciation": self.pronunciation_score,
                "content": self.content_score,
            },
            "metrics": metrics_data,
            "acoustic": acoustic_data,
            "weaknesses": self.weaknesses,
            "contentFeedback": self.content_feedback,
            "feedback": {
                "summary": self.summary or "",
                "strengths": self.strengths,
                "improvements": self.improvements,
                "suggestions": self.suggestions,
                "sentenceCorrections": coaching_data.get("sentence_corrections", []),
                "vocabularyAlternatives": coaching_data.get("vocabulary_alternatives", []),
                "naturalRewrites": coaching_data.get("natural_rewrites", []),
                "practiceRecommendations": coaching_data.get("practice_recommendations", []),
                "overallAssessment": coaching_data.get("overall_assessment", self.summary or ""),
            },
        }


class UserSettingsModel(Base):
    """Stores per-user workspace preferences and configurable targets."""
    __tablename__ = "user_settings"

    id = Column(String(80), primary_key=True, default="default")
    user_id = Column(String(50), index=True, nullable=True)
    display_name = Column(String(120), default="Speaker")
    default_language = Column(String(40), default="auto")
    default_daily_duration_seconds = Column(Integer, default=60)
    retain_audio = Column(Boolean, default=True)
    target_overall_score = Column(Integer, default=80)
    target_wpm_min = Column(Integer, default=115)
    target_wpm_max = Column(Integer, default=155)
    weekly_practice_goal = Column(Integer, default=5)
    updated_at = Column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)

    def to_dict(self) -> dict:
        return {
            "displayName": self.display_name,
            "defaultLanguage": self.default_language,
            "defaultDailyDurationSeconds": int(self.default_daily_duration_seconds or 60),
            "retainAudio": bool(self.retain_audio),
            "targetOverallScore": int(self.target_overall_score or 80),
            "targetWpmMin": int(self.target_wpm_min or 115),
            "targetWpmMax": int(self.target_wpm_max or 155),
            "weeklyPracticeGoal": int(self.weekly_practice_goal or 5),
            "updatedAt": self.updated_at.isoformat() if self.updated_at else None,
        }


class PracticeGoalModel(Base):
    """User-owned or system-recommended personalized communication goals."""
    __tablename__ = "practice_goals"

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), index=True, nullable=True)
    title = Column(String(200), nullable=False)
    metric = Column(String(40), nullable=False)  # fluency | clarity | vocabulary | delivery | grammar | overall | fillers
    target_value = Column(Float, nullable=False)
    baseline_value = Column(Float, nullable=True)
    current_value = Column(Float, nullable=True)
    status = Column(String(30), default="active")  # active | achieved | dismissed
    source = Column(String(30), default="user")    # user | recommended
    created_at = Column(DateTime, default=utcnow_naive)
    achieved_at = Column(DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "metric": self.metric,
            "targetValue": round(float(self.target_value), 1),
            "baselineValue": round(float(self.baseline_value), 1) if self.baseline_value is not None else None,
            "currentValue": round(float(self.current_value), 1) if self.current_value is not None else None,
            "status": self.status,
            "source": self.source,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "achievedAt": self.achieved_at.isoformat() if self.achieved_at else None,
        }


class DailyPracticeCompletionModel(Base):
    """Tracks completed daily speaking exercises linked to evaluations."""
    __tablename__ = "daily_completions"

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), index=True, nullable=True)
    practice_date = Column(String(20), index=True, nullable=False)  # YYYY-MM-DD
    topic_id = Column(String(80), nullable=False)
    topic_title = Column(String(255), nullable=False)
    category = Column(String(60), nullable=False)
    target_duration_seconds = Column(Integer, default=60)
    actual_duration_seconds = Column(Float, default=0.0)
    evaluation_id = Column(String(50), nullable=True)
    overall_score = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow_naive)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "practiceDate": self.practice_date,
            "topicId": self.topic_id,
            "topicTitle": self.topic_title,
            "category": self.category,
            "targetDurationSeconds": int(self.target_duration_seconds or 60),
            "actualDurationSeconds": round(float(self.actual_duration_seconds or 0.0), 1),
            "evaluationId": self.evaluation_id,
            "overallScore": int(self.overall_score or 0),
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
