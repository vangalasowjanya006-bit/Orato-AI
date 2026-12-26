from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    database: str
    app_name: str
    version: str
    environment: str
    gemini_configured: bool
    whisper_model: str


class UploadResponse(BaseModel):
    status: str
    file_id: str
    filename: str
    file_size_bytes: int


class AnalyzeRequest(BaseModel):
    file_id: str = Field(..., min_length=8, max_length=64, pattern=r"^[a-fA-F0-9]+$")
    language: Optional[str] = Field("auto")
    practice_mode: str = Field("free_speech", pattern=r"^(free_speech|interview|presentation|daily)$")
    prompt_category: Optional[str] = Field(None, max_length=60)
    prompt_text: Optional[str] = Field(None, max_length=1000)
    topic: Optional[str] = Field(None, max_length=255)
    topic_id: Optional[str] = Field(None, max_length=80)
    target_duration_seconds: Optional[int] = Field(None, ge=10, le=1800)
    retain_audio: Optional[bool] = None
    expected_keywords: Optional[List[str]] = None


class DeleteResponse(BaseModel):
    status: str
    message: str
    audio_deleted: bool = False


class GoalCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    metric: str = Field(..., pattern=r"^(overall|fluency|clarity|vocabulary|delivery|grammar|fillers)$")
    target_value: float = Field(..., ge=0, le=100)
    baseline_value: Optional[float] = Field(None, ge=0, le=100)
    source: str = Field("user", pattern=r"^(user|recommended)$")


class GoalUpdateRequest(BaseModel):
    status: str = Field(..., pattern=r"^(active|achieved|dismissed)$")


class SettingsUpdateRequest(BaseModel):
    displayName: Optional[str] = Field(None, min_length=1, max_length=120)
    defaultLanguage: Optional[str] = Field(None, max_length=40)
    defaultDailyDurationSeconds: Optional[int] = Field(None, ge=15, le=600)
    retainAudio: Optional[bool] = None
    targetOverallScore: Optional[int] = Field(None, ge=40, le=100)
    targetWpmMin: Optional[int] = Field(None, ge=60, le=180)
    targetWpmMax: Optional[int] = Field(None, ge=100, le=240)
    weeklyPracticeGoal: Optional[int] = Field(None, ge=1, le=21)


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class HistoryListResponse(BaseModel):
    items: List[Dict[str, Any]]
    total: int
    page: int
    pageSize: int
    totalPages: int
