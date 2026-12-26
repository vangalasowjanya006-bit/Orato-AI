import asyncio
import logging
import os
import re
import time
import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.config.settings import settings
from backend.app.database import crud
from backend.app.database.session import get_db
from backend.app.models.evaluation import (
    DailyPracticeCompletionModel,
    EvaluationModel,
    PracticeGoalModel,
    UserModel,
)
from backend.app.schemas.evaluation import (
    AnalyzeRequest,
    DeleteResponse,
    GoalCreateRequest,
    GoalUpdateRequest,
    HealthResponse,
    HistoryListResponse,
    LoginRequest,
    RegisterRequest,
    SettingsUpdateRequest,
    UploadResponse,
)
from backend.app.services.analytics import compute_analytics_summary
from backend.app.services.audio_analysis import analyze_audio_acoustics, load_mono_audio
from backend.app.services.auth import (
    ensure_demo_user,
    get_current_jti,
    get_current_user,
    hash_password,
    is_valid_email,
    issue_user_session,
    normalize_email,
    validate_password_strength,
    verify_password,
)
from backend.app.services.learning import compute_learning_progress
from backend.app.services.llm import generate_coach_feedback, get_gemini_api_key
from backend.app.services.pdf import build_evaluation_pdf
from backend.app.services.practice import (
    evaluate_answer_content,
    get_daily_topic,
    get_interview_questions,
    get_presentation_topics,
)
from backend.app.services.scorer import score_speech
from backend.app.services.speech import transcribe_audio

logger = logging.getLogger(__name__)
router = APIRouter()

ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".webm"}
MAX_FILENAME_LENGTH = 100
MAX_FILE_SIZE = settings.MAX_CONTENT_LENGTH

ALLOWED_MIME_TYPES = {
    "audio/wav", "audio/x-wav", "audio/wave", "audio/x-pn-wav",
    "audio/mpeg", "audio/mp3",
    "audio/x-m4a", "audio/m4a", "audio/mp4",
    "audio/ogg", "audio/x-ogg", "application/ogg",
    "audio/webm", "video/webm", "audio/x-webm",
    "application/octet-stream",  # Some browsers/clients omit audio mime on valid extensions
}


def _safe_resolve_upload(file_id: str) -> Optional[str]:
    """Resolves a strict hex UUID file_id inside AUDIO_UPLOAD_DIR preventing path traversal."""
    if not re.fullmatch(r"[a-fA-F0-9]{8,64}", file_id):
        return None
    upload_dir = os.path.abspath(settings.AUDIO_UPLOAD_DIR)
    if not os.path.isdir(upload_dir):
        return None
    for entry in os.listdir(upload_dir):
        stem, ext = os.path.splitext(entry)
        if stem == file_id and ext.lower() in ALLOWED_EXTENSIONS:
            full_path = os.path.abspath(os.path.join(upload_dir, entry))
            if os.path.commonpath([upload_dir, full_path]) == upload_dir and os.path.isfile(full_path):
                return full_path
    return None


def _safe_remove_file(filepath: Optional[str]) -> bool:
    if not filepath:
        return False
    try:
        upload_dir = os.path.abspath(settings.AUDIO_UPLOAD_DIR)
        resolved = os.path.abspath(filepath)
        if os.path.commonpath([upload_dir, resolved]) == upload_dir and os.path.isfile(resolved):
            os.remove(resolved)
            return True
    except Exception as exc:
        logger.warning("Failed removing audio file '%s': %s", filepath, exc)
    return False


def _parse_iso_date(value: Optional[str], end_of_day: bool = False) -> Optional[datetime]:
    if not value or not value.strip():
        return None
    raw = value.strip()
    try:
        if len(raw) == 10:
            d = date.fromisoformat(raw)
            return datetime(d.year, d.month, d.day, 23, 59, 59) if end_of_day else datetime(d.year, d.month, d.day, 0, 0, 0)
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid date format: '{raw}'. Use YYYY-MM-DD.")


# --------------------------------------------------------------------------
# SYSTEM & HEALTH
# --------------------------------------------------------------------------

@router.get("/", response_model=HealthResponse)
async def api_root(db: AsyncSession = Depends(get_db)):
    return await get_health(db)


@router.get("/health", response_model=HealthResponse)
async def get_health(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
        db_status = "healthy"
    except Exception as exc:
        logger.error("Database health check failed: %s", exc)
        db_status = "unhealthy"
    return HealthResponse(
        status="online" if db_status == "healthy" else "degraded",
        database=db_status,
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        gemini_configured=bool(get_gemini_api_key()),
        whisper_model=settings.WHISPER_MODEL_NAME,
    )


# --------------------------------------------------------------------------
# AUTHENTICATION & DEMO ACCESS
# --------------------------------------------------------------------------

@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
async def register_user(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    full_name = payload.full_name.strip()
    if len(full_name) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter your full name.")

    email = normalize_email(payload.email)
    if not is_valid_email(email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid email address.")

    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Passwords do not match.")

    pw_err = validate_password_strength(payload.password)
    if pw_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_err)

    existing = await crud.get_user_by_email(db, email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = UserModel(
        id=str(uuid.uuid4()),
        full_name=full_name,
        email=email,
        password_hash=hash_password(payload.password),
        is_demo=False,
    )
    await crud.create_user(db, user)
    await crud.get_or_create_settings(db, user_id=user.id, display_name=full_name)
    token, _, expires_at = await issue_user_session(db, user)
    await db.commit()
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresAt": expires_at.isoformat(),
        "user": user.to_safe_dict(),
    }


@router.post("/auth/login")
async def login_user(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    email = normalize_email(payload.email)
    user = await crud.get_user_by_email(db, email)
    if not user or user.is_demo or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
        )

    token, _, expires_at = await issue_user_session(db, user)
    await db.commit()
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresAt": expires_at.isoformat(),
        "user": user.to_safe_dict(),
    }


@router.post("/auth/demo")
async def login_demo(db: AsyncSession = Depends(get_db)):
    if not settings.DEMO_MODE_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo access is currently disabled.",
        )
    demo_user = await ensure_demo_user(db)
    await crud.get_or_create_settings(db, user_id=demo_user.id, display_name=demo_user.full_name)
    token, _, expires_at = await issue_user_session(db, demo_user)
    await db.commit()
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresAt": expires_at.isoformat(),
        "user": demo_user.to_safe_dict(),
    }


@router.post("/auth/logout")
async def logout_user(
    current_user: UserModel = Depends(get_current_user),
    jti: Optional[str] = Depends(get_current_jti),
    db: AsyncSession = Depends(get_db),
):
    if jti:
        await crud.revoke_auth_session(db, jti)
    await db.commit()
    return {"status": "logged_out", "message": "Signed out successfully."}


@router.get("/auth/me")
async def get_auth_me(current_user: UserModel = Depends(get_current_user)):
    return {"user": current_user.to_safe_dict()}


# --------------------------------------------------------------------------
# AUDIO UPLOAD & UNIFIED SPEECH EVALUATION PIPELINE
# --------------------------------------------------------------------------

@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_audio(
    file: UploadFile = File(...),
    current_user: UserModel = Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing filename. Please provide a valid audio file.")
    if len(file.filename) > MAX_FILENAME_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Filename exceeds maximum length limit of {MAX_FILENAME_LENGTH} characters.",
        )

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format: '{ext}'. Supported formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    # Strip optional codecs suffix e.g. "audio/webm;codecs=opus"
    base_mime = (file.content_type or "").split(";", 1)[0].strip().lower()
    if base_mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid MIME type: '{file.content_type}'. Upload a valid audio file.",
        )

    upload_dir = settings.AUDIO_UPLOAD_DIR
    os.makedirs(upload_dir, exist_ok=True)
    file_id = uuid.uuid4().hex
    dest_path = os.path.join(upload_dir, f"{file_id}{ext}")

    total_bytes = 0
    try:
        with open(dest_path, "wb") as out:
            while chunk := await file.read(65536):
                total_bytes += len(chunk)
                if total_bytes > MAX_FILE_SIZE:
                    out.close()
                    _safe_remove_file(dest_path)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum size limit of {MAX_FILE_SIZE // (1024 * 1024)}MB.",
                    )
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        _safe_remove_file(dest_path)
        logger.error("Failed persisting upload: %s", exc)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed saving uploaded audio file.")

    if total_bytes == 0:
        _safe_remove_file(dest_path)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file uploaded. Please supply valid audio.")
    if total_bytes < 100:
        _safe_remove_file(dest_path)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Corrupted audio file. Audio header is incomplete.")

    return UploadResponse(
        status="uploaded",
        file_id=file_id,
        filename=os.path.basename(file.filename),
        file_size_bytes=total_bytes,
    )


@router.post("/analyze")
async def analyze_speech(
    request: AnalyzeRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Unified analysis pipeline used by all 4 practice modes:
    1. Single audio decode (shared waveform across acoustics + STT)
    2. Acoustic signal analysis (offloaded off event loop)
    3. Whisper STT transcription (cached singleton, offloaded off event loop)
    4. Deterministic 5-pillar scoring
    5. Separate content-structure evaluation for structured modes
    6. Structured Gemini AI coaching (with honest grounded fallback)
    7. Database persistence + optional audio retention
    """
    t_total_start = time.perf_counter()
    target_file = _safe_resolve_upload(request.file_id)
    if not target_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded audio file was not found. Please upload or record again.",
        )

    user_cfg = await crud.get_or_create_settings(db, user_id=current_user.id, display_name=current_user.full_name)
    retain_audio = user_cfg.retain_audio if request.retain_audio is None else bool(request.retain_audio)

    # 1. Single audio decode (shared waveform — eliminates duplicate FFmpeg subprocesses)
    t0 = time.perf_counter()
    try:
        preloaded_audio = await asyncio.to_thread(load_mono_audio, target_file, 16000)
    except ValueError as exc:
        if not retain_audio:
            _safe_remove_file(target_file)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        logger.warning("Audio decode failed for file_id=%s: %s", request.file_id[:8], exc)
        if not retain_audio:
            _safe_remove_file(target_file)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Corrupted or unsupported audio file.")
    decode_ms = round((time.perf_counter() - t0) * 1000, 1)

    # 2. Acoustic analysis & 3. Whisper STT run concurrently off the asyncio event loop reusing decoded waveform
    def _timed_call(fn, *args):
        ts = time.perf_counter()
        out = fn(*args)
        return out, round((time.perf_counter() - ts) * 1000, 1)

    t_media0 = time.perf_counter()
    try:
        (acoustic_data, acoustic_ms), (stt_result, transcription_ms) = await asyncio.gather(
            asyncio.to_thread(_timed_call, analyze_audio_acoustics, target_file, preloaded_audio),
            asyncio.to_thread(_timed_call, transcribe_audio, target_file, request.language, preloaded_audio),
        )
    except ValueError as exc:
        if not retain_audio:
            _safe_remove_file(target_file)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        logger.error("Transcription failed for file_id=%s: %s", request.file_id[:8], exc, exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Audio transcription failed.")
    parallel_media_ms = round((time.perf_counter() - t_media0) * 1000, 1)

    transcript = stt_result["transcript"]
    duration = float(stt_result["duration"] or acoustic_data.get("durationSeconds") or 0.0)
    segments = stt_result.get("segments", [])

    # 4. Deterministic 5-pillar scoring (fast, offloaded safely)
    t0 = time.perf_counter()
    scored = await asyncio.to_thread(score_speech, transcript, duration, acoustic_data, segments)
    scoring_ms = round((time.perf_counter() - t0) * 1000, 1)

    # 5. Separate content quality check (for Interview, Presentation, Daily)
    content_feedback = evaluate_answer_content(
        transcript=transcript,
        practice_mode=request.practice_mode,
        prompt_text=request.prompt_text or request.topic,
        target_duration_seconds=request.target_duration_seconds,
        actual_duration_seconds=duration,
        expected_keywords=request.expected_keywords,
    )
    content_score = content_feedback["contentScore"] if content_feedback else None

    # 6. Structured AI coaching (Gemini with honest fallback)
    t0 = time.perf_counter()
    ai_feedback = await generate_coach_feedback(
        transcript=transcript,
        scores={
            "fluency": scored["fluency"],
            "clarity": scored["clarity"],
            "vocabulary": scored["vocabulary"],
            "delivery": scored["delivery"] if acoustic_data.get("measured") else None,
            "grammar": scored["grammar"],
            "overall": scored["overall"],
        },
        category=scored["category"],
        metrics=scored["metrics"],
        practice_mode=request.practice_mode,
        prompt_text=request.prompt_text or request.topic,
        content_feedback=content_feedback,
        api_key=settings.GEMINI_API_KEY,
    )
    coaching_ms = round((time.perf_counter() - t0) * 1000, 1)

    # 7. Persist evaluation
    t0 = time.perf_counter()
    eval_id = str(uuid.uuid4())
    kept_filepath = target_file if retain_audio else None
    if not retain_audio:
        _safe_remove_file(target_file)

    db_eval = EvaluationModel(
        id=eval_id,
        user_id=current_user.id,
        practice_mode=request.practice_mode,
        prompt_category=request.prompt_category,
        prompt_text=request.prompt_text,
        topic=request.topic or (request.prompt_text[:120] if request.prompt_text else None),
        target_duration_seconds=request.target_duration_seconds,
        audio_filename=os.path.basename(target_file),
        audio_filepath=kept_filepath,
        audio_retained=retain_audio,
        duration_seconds=duration,
        word_count=scored["wordCount"],
        words_per_minute=scored["wpm"],
        filler_word_count=scored["fillerCount"],
        pause_count=scored["pauseCount"],
        transcript=transcript,
        overall_score=scored["overall"],
        fluency_score=scored["fluency"],
        clarity_score=scored["clarity"],
        vocabulary_score=scored["vocabulary"],
        confidence_score=scored["confidence"],
        delivery_score=scored["delivery"],
        grammar_score=scored["grammar"],
        pronunciation_score=scored["pronunciation"],
        content_score=content_score,
        ai_source=ai_feedback["ai_source"],
        summary=ai_feedback["summary"],
        detected_language=stt_result["language"],
        performance_category=scored["category"],
    )
    db_eval.strengths = ai_feedback["strengths"]
    db_eval.improvements = ai_feedback["improvements"]
    db_eval.suggestions = ai_feedback["suggestions"]
    db_eval.metrics = scored["metrics"]
    db_eval.acoustic = acoustic_data
    db_eval.coaching = ai_feedback
    db_eval.content_feedback = content_feedback or {}
    db_eval.weaknesses = scored["weaknesses"]

    await crud.create_evaluation(db, db_eval)

    if request.practice_mode == "daily":
        completion = DailyPracticeCompletionModel(
            id=str(uuid.uuid4()),
            user_id=current_user.id,
            practice_date=date.today().isoformat(),
            topic_id=request.topic_id or "custom_daily",
            topic_title=request.topic or (request.prompt_text[:120] if request.prompt_text else "Daily Practice"),
            category=request.prompt_category or "Daily",
            target_duration_seconds=request.target_duration_seconds or user_cfg.default_daily_duration_seconds,
            actual_duration_seconds=duration,
            evaluation_id=eval_id,
            overall_score=scored["overall"],
        )
        await crud.create_daily_completion(db, completion)

    await db.commit()
    persistence_ms = round((time.perf_counter() - t0) * 1000, 1)
    total_ms = round((time.perf_counter() - t_total_start) * 1000, 1)

    # Structured performance log (zero API keys, zero transcript text)
    logger.info(
        "Evaluation timings mode=%s engine=%s dur=%.1fs words=%d decode=%.1fms acoustic=%.1fms stt=%.1fms media=%.1fms score=%.1fms coach=%.1fms(%s) db=%.1fms total=%.1fms",
        request.practice_mode,
        stt_result.get("engine", "unknown"),
        duration,
        scored["wordCount"],
        decode_ms,
        acoustic_ms,
        transcription_ms,
        parallel_media_ms,
        scoring_ms,
        coaching_ms,
        ai_feedback["ai_source"],
        persistence_ms,
        total_ms,
    )

    payload = db_eval.to_dict(include_audio_available=bool(kept_filepath and os.path.isfile(kept_filepath)))
    payload.update({
        "fluency_score": scored["fluency"],
        "clarity_score": scored["clarity"],
        "vocabulary_score": scored["vocabulary"],
        "delivery_score": scored["delivery"],
        "grammar_score": scored["grammar"],
        "confidence_score": scored["confidence"],
        "overall_score": scored["overall"],
        "strengths": ai_feedback["strengths"],
        "improvements": ai_feedback["improvements"],
        "suggestions": ai_feedback["suggestions"],
        "summary": ai_feedback["summary"],
        "ai_notice": ai_feedback.get("ai_notice", ""),
        "timings": {
            "decodeMs": decode_ms,
            "acousticMs": acoustic_ms,
            "transcriptionMs": transcription_ms,
            "mediaAndTranscriptionMs": parallel_media_ms,
            "scoringMs": scoring_ms,
            "coachingMs": coaching_ms,
            "persistenceMs": persistence_ms,
            "totalMs": total_ms,
            "whisperEngine": stt_result.get("engine", "unknown"),
            "whisperModel": stt_result.get("model", settings.WHISPER_MODEL_NAME),
        },
    })
    return payload


# --------------------------------------------------------------------------
# PRACTICE MODES ENDPOINTS
# --------------------------------------------------------------------------

@router.get("/practice/interview/questions")
async def list_interview_questions(category: Optional[str] = Query(None)):
    return {"questions": get_interview_questions(category)}


@router.get("/practice/presentation/topics")
async def list_presentation_topics():
    return {"topics": get_presentation_topics()}


@router.get("/practice/daily/topic")
async def fetch_daily_topic(
    mode: str = Query("daily", pattern=r"^(daily|random)$"),
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    evals = await crud.get_all_evaluations(db, user_id=current_user.id)
    goals = await crud.list_goals(db, user_id=current_user.id)
    completions = await crud.list_daily_completions(db, user_id=current_user.id, limit=30)
    progress = compute_learning_progress(evals, goals, completions)
    weak_keys = [w["key"] for w in progress.get("recurringWeaknesses", [])[:3]]
    topic = get_daily_topic(mode=mode, target_weaknesses=weak_keys or None)
    return {
        "topic": topic,
        "streakDays": progress.get("currentStreakDays", 0),
        "recentCompletions": [c.to_dict() for c in completions[:10]],
    }


@router.get("/practice/daily/completions")
async def get_daily_completions(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items = await crud.list_daily_completions(db, user_id=current_user.id, limit=60)
    return {"completions": [c.to_dict() for c in items]}


# --------------------------------------------------------------------------
# ANALYTICS & PERSONALIZED LEARNING
# --------------------------------------------------------------------------

@router.get("/analytics/summary")
async def get_analytics_summary(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    evals = await crud.get_all_evaluations(db, user_id=current_user.id)
    return compute_analytics_summary(evals)


@router.get("/learning/progress")
async def get_learning_progress(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    evals = await crud.get_all_evaluations(db, user_id=current_user.id)
    goals = await crud.list_goals(db, user_id=current_user.id)
    completions = await crud.list_daily_completions(db, user_id=current_user.id, limit=60)
    return compute_learning_progress(evals, goals, completions)


@router.post("/learning/goals", status_code=status.HTTP_201_CREATED)
async def create_practice_goal(
    payload: GoalCreateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    goal = PracticeGoalModel(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        title=payload.title.strip(),
        metric=payload.metric,
        target_value=payload.target_value,
        baseline_value=payload.baseline_value,
        source=payload.source,
        status="active",
    )
    await crud.create_goal(db, goal)
    await db.commit()
    return goal.to_dict()


@router.patch("/learning/goals/{goal_id}")
async def update_practice_goal(
    goal_id: str,
    payload: GoalUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    goal = await crud.get_goal_by_id(db, goal_id, user_id=current_user.id)
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")
    goal.status = payload.status
    if payload.status == "achieved":
        goal.achieved_at = datetime.utcnow()
    await db.commit()
    return goal.to_dict()


@router.delete("/learning/goals/{goal_id}", response_model=DeleteResponse)
async def remove_practice_goal(
    goal_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Deleting goals is disabled in Demo Mode. Create an account to manage your own data.",
        )
    deleted = await crud.delete_goal(db, goal_id, user_id=current_user.id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")
    await db.commit()
    return DeleteResponse(status="deleted", message="Goal removed successfully.")


# --------------------------------------------------------------------------
# EVALUATION HISTORY, COMPARISON, AUDIO PLAYBACK & PDF REPORTS
# --------------------------------------------------------------------------

@router.get("/history", response_model=List[Dict[str, Any]])
async def get_history_legacy(
    search: Optional[str] = Query(None),
    practice_mode: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    sort_by: str = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=200),
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Returns filtered evaluation list owned by the authenticated user."""
    rows, _ = await crud.get_evaluations(
        db,
        user_id=current_user.id,
        search=search,
        practice_mode=practice_mode,
        date_from=_parse_iso_date(date_from, end_of_day=False),
        date_to=_parse_iso_date(date_to, end_of_day=True),
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )
    return [r.to_dict() for r in rows]


@router.get("/history/paged", response_model=HistoryListResponse)
async def get_history_paged(
    search: Optional[str] = Query(None),
    practice_mode: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    sort_by: str = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=100),
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows, total = await crud.get_evaluations(
        db,
        user_id=current_user.id,
        search=search,
        practice_mode=practice_mode,
        date_from=_parse_iso_date(date_from, end_of_day=False),
        date_to=_parse_iso_date(date_to, end_of_day=True),
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )
    total_pages = max(1, (total + page_size - 1) // page_size)
    return HistoryListResponse(
        items=[r.to_dict() for r in rows],
        total=total,
        page=page,
        pageSize=page_size,
        totalPages=total_pages,
    )


@router.get("/evaluations/compare")
async def compare_evaluations(
    id_a: str = Query(...),
    id_b: str = Query(...),
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ea = await crud.get_evaluation_by_id(db, id_a, user_id=current_user.id)
    eb = await crud.get_evaluation_by_id(db, id_b, user_id=current_user.id)
    if not ea or not eb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or both evaluations were not found.")
    da, db_dict = ea.to_dict(), eb.to_dict()
    deltas = {
        k: db_dict["scores"][k] - da["scores"][k]
        for k in ("overall", "fluency", "clarity", "vocabulary", "delivery", "grammar")
    }
    deltas["wpm"] = db_dict["wpm"] - da["wpm"]
    deltas["fillerCount"] = db_dict["fillerCount"] - da["fillerCount"]
    return {"base": da, "target": db_dict, "deltas": deltas}


@router.get("/report/{eval_id}")
async def get_report(
    eval_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    db_eval = await crud.get_evaluation_by_id(db, eval_id, user_id=current_user.id)
    if not db_eval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Speech report '{eval_id}' not found.")
    return db_eval.to_dict()


@router.get("/audio/{eval_id}")
async def stream_evaluation_audio(
    eval_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    db_eval = await crud.get_evaluation_by_id(db, eval_id, user_id=current_user.id)
    if not db_eval or not db_eval.audio_retained or not db_eval.audio_filepath:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio recording is not retained for this evaluation.")
    upload_dir = os.path.abspath(settings.AUDIO_UPLOAD_DIR)
    resolved = os.path.abspath(db_eval.audio_filepath)
    if os.path.commonpath([upload_dir, resolved]) != upload_dir or not os.path.isfile(resolved):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored audio file is no longer available.")
    return FileResponse(resolved, filename=db_eval.audio_filename or os.path.basename(resolved))


@router.delete("/history/{eval_id}", response_model=DeleteResponse)
async def delete_history_item(
    eval_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Deleting evaluations is disabled in Demo Mode. Create an account to manage your own history.",
        )
    removed = await crud.delete_evaluation(db, eval_id, user_id=current_user.id)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Evaluation '{eval_id}' not found.")
    audio_deleted = _safe_remove_file(removed.audio_filepath)
    await db.commit()
    return DeleteResponse(
        status="deleted",
        message="Evaluation record deleted successfully.",
        audio_deleted=audio_deleted,
    )


@router.get("/report/{eval_id}/pdf")
async def download_report_pdf(
    eval_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    db_eval = await crud.get_evaluation_by_id(db, eval_id, user_id=current_user.id)
    if not db_eval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Evaluation '{eval_id}' not found.")

    eval_data = db_eval.to_dict()
    all_evals = await crud.get_all_evaluations(db, user_id=current_user.id)
    summary = compute_analytics_summary(all_evals)
    pdf_buffer = build_evaluation_pdf(eval_data, historical_context=summary)
    filename = f"Orato_Report_{eval_id[:8]}.pdf"
    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --------------------------------------------------------------------------
# SETTINGS
# --------------------------------------------------------------------------

@router.get("/settings")
async def get_user_settings(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cfg = await crud.get_or_create_settings(db, user_id=current_user.id, display_name=current_user.full_name)
    await db.commit()
    return {
        "preferences": cfg.to_dict(),
        "system": {
            "appName": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.APP_ENV,
            "whisperModel": settings.WHISPER_MODEL_NAME,
            "geminiConfigured": bool(get_gemini_api_key()),
            "geminiModel": settings.GEMINI_MODEL,
            "maxUploadMb": MAX_FILE_SIZE // (1024 * 1024),
            "scoringWeights": settings.scoring_weights,
            "databaseBackend": "SQLite" if settings.async_database_url.startswith("sqlite") else "PostgreSQL",
        },
    }


@router.put("/settings")
async def update_user_settings(
    payload: SettingsUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cfg = await crud.get_or_create_settings(db, user_id=current_user.id, display_name=current_user.full_name)
    if payload.displayName is not None:
        cfg.display_name = payload.displayName.strip()
    if payload.defaultLanguage is not None:
        cfg.default_language = payload.defaultLanguage.strip().lower()
    if payload.defaultDailyDurationSeconds is not None:
        cfg.default_daily_duration_seconds = payload.defaultDailyDurationSeconds
    if payload.retainAudio is not None:
        cfg.retain_audio = payload.retainAudio
    if payload.targetOverallScore is not None:
        cfg.target_overall_score = payload.targetOverallScore
    if payload.targetWpmMin is not None:
        cfg.target_wpm_min = payload.targetWpmMin
    if payload.targetWpmMax is not None:
        cfg.target_wpm_max = max(payload.targetWpmMax, cfg.target_wpm_min + 10)
    if payload.weeklyPracticeGoal is not None:
        cfg.weekly_practice_goal = payload.weeklyPracticeGoal
    await db.commit()
    return {"status": "updated", "preferences": cfg.to_dict()}
