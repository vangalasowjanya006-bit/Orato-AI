# Orato AI

## Project Overview

Orato AI is a speech intelligence and communication coaching web application for evaluating spoken delivery, practicing structured scenarios, and tracking progress over time.

Users can record audio in the browser or upload audio files. The backend transcribes speech with Faster-Whisper (with a targeted Gemini audio fallback for Telugu script when needed), analyzes acoustic signals from the waveform, computes deterministic five-pillar scores, generates coaching feedback using Google Gemini with a rule-based fallback, and exports multilingual PDF reports.

## Key Features

- **Audio Recording and Upload:** Record live speech or upload WAV, MP3, M4A, OGG, or WEBM files up to 20 MB with optional audio retention for playback.
- **Multilingual Speech Transcription:** Uses Faster-Whisper (`small`, INT8) with automatic language detection and explicit support for English, Telugu, Hindi, Tamil, and Kannada. When Telugu script output from Whisper falls back to non-Telugu characters or loops and `GEMINI_API_KEY` is configured, Orato AI uses Gemini audio transcription as a fallback to preserve Telugu script.
- **Five-Pillar Evaluation:** Scores each recording from 0 to 100 across Fluency (22%), Clarity (22%), Vocabulary (16%), Acoustic Delivery (22%), and Grammar (18%).
- **AI Coaching and Fallback:** Uses Google Gemini (`gemini-3-flash-preview` by default) for structured assessments, strengths, improvement areas, sentence corrections, vocabulary alternatives, and practice drills. Automatically falls back to deterministic local rules when Gemini is unavailable and clearly labels the feedback source.
- **Practice Modes:** Supports Free Speech, Interview Practice, Presentation Practice, and Daily Speaking Practice.
- **Accounts and Demo Access:** Includes email/password registration, login, logout with server-side session revocation, `scrypt` password hashing, and strict per-user ownership of evaluations, analytics, goals, and PDF exports. **Continue as Demo** opens a clean, empty isolated demo workspace where deletions are disabled.
- **Analytics and History:** Tracks overall and per-pillar trends, recurring weaknesses, 30-day activity, practice streaks, goals, searchable/filterable history, and side-by-side comparisons.
- **Multilingual PDF Reports:** Generates downloadable ReportLab PDF scorecards using bundled Noto Sans Unicode fonts for English, Telugu, Devanagari, Tamil, and Kannada text.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18.2, TypeScript 5.2, Vite 5.0, Recharts 3.11, Lucide React 0.407 |
| Backend | Python 3.11.9, FastAPI 0.111.0, Uvicorn 0.30.1, Pydantic 2.7.4 |
| Database | SQLAlchemy 2.0.31, SQLite (`aiosqlite` 0.20.0), PostgreSQL (`asyncpg` 0.29.0) |
| Speech Recognition | Faster-Whisper (`>=1.1.0`, INT8) |
| Audio Processing | NumPy 1.26.4, SoundFile 0.12.1, `imageio-ffmpeg` (`>=0.6.0`), FFmpeg |
| AI Coaching | Google Gemini API (`gemini-3-flash-preview`), HTTPX 0.27.0 |
| PDF Generation | ReportLab 4.2.2, bundled Noto Sans Unicode TTF fonts |
| Deployment | Docker, Docker Compose, Nginx 1.27 |

## Screenshots

### Dashboard
![Orato AI Dashboard](docs/screenshots/dashboard.png)

### Speech Evaluation Results
![Orato AI Speech Evaluation Results](docs/screenshots/evaluation.png)

## Installation and Setup

### Prerequisites

- Python 3.11
- Node.js 18 or later and npm
- FFmpeg (for audio decoding)

### 1. Clone the Repository

```bash
git clone https://github.com/vangalasowjanya006-bit/Orato-AI.git
cd Orato-AI
```

### 2. Backend Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Frontend Setup

```bash
cd frontend
npm install
cd ..
```

### 4. Configure Environment

Copy `.env.example` to `.env` and fill in your values:

```powershell
Copy-Item .env.example .env
```

On macOS / Linux:

```bash
cp .env.example .env
```

## Environment Variables

| Variable | Default / Example | Description |
|---|---|---|
| `APP_NAME` | `Orato AI` | Application name exposed in API metadata and health checks. |
| `APP_ENV` | `development` | Environment mode (`development` or `production`). |
| `DEBUG` | `false` | Enables debug behavior and API docs in production when `true`. |
| `API_V1_STR` | `/api/v1` | Prefix for backend API endpoints. |
| `HOST` | `0.0.0.0` | Server bind host. |
| `PORT` | `8000` | Server bind port. |
| `SECRET_KEY` | `replace-with-a-strong-random-secret-key` | Secret used to sign authentication tokens. |
| `AUTH_TOKEN_EXPIRE_HOURS` | `72` | Session token lifetime in hours. |
| `DEMO_MODE_ENABLED` | `true` | Enables or disables isolated Demo Mode access. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed frontend origins. |
| `DATABASE_URL` | `sqlite:///./data/orato.db` | SQLite URL for local dev or PostgreSQL URL for production. |
| `AUDIO_UPLOAD_DIR` | `static/uploads` | Storage directory for uploaded/retained audio files. |
| `MAX_CONTENT_LENGTH` | `20971520` | Maximum audio upload size in bytes (20 MB). |
| `RETAIN_AUDIO_DEFAULT` | `true` | Default preference for keeping audio for playback. |
| `WHISPER_MODEL_NAME` | `small` | Multilingual Whisper model size for Faster-Whisper. |
| `WHISPER_ENGINE` | `auto` | Transcription engine (`auto`, `faster_whisper`, or `transformers`). |
| `WHISPER_COMPUTE_TYPE` | `int8` | Compute type for Faster-Whisper on CPU. |
| `PRELOAD_WHISPER` | `false` | Loads Whisper at startup when `true`. |
| `MODEL_CACHE_DIR` | `ai/models` | Local model cache directory. |
| `GEMINI_API_KEY` | `YOUR_GEMINI_API_KEY_HERE` | Optional Gemini API key for AI coaching and Telugu script fallback. |
| `GEMINI_MODEL` | `gemini-3-flash-preview` | Gemini model used for coaching feedback. |
| `GEMINI_TIMEOUT_SECONDS` | `15` | Request timeout for Gemini calls in seconds. |
| `WEIGHT_FLUENCY` | `0.22` | Fluency weight (weights auto-normalize). |
| `WEIGHT_CLARITY` | `0.22` | Clarity weight. |
| `WEIGHT_VOCABULARY` | `0.16` | Vocabulary weight. |
| `WEIGHT_DELIVERY` | `0.22` | Delivery weight. |
| `WEIGHT_GRAMMAR` | `0.18` | Grammar weight. |
| `LOG_LEVEL` | `INFO` | Logging level. |
| `LOG_FORMAT` | `text` | Log format (`text` or `json`). |
| `LOG_FILE` | `logs/orato.log` | Local rotating log file path. |
| `VITE_API_BASE_URL` | *(empty locally)* | Backend origin URL when frontend and backend are hosted separately. |

## Running Locally

Start the backend from the project root:

```bash
python -m uvicorn backend.app.main:app --reload --port 8000
```

Start the frontend in a second terminal:

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser. From the landing page select **Get Started** or **Login** to register, sign in, or choose **Continue as Demo**.

## Running with Docker

Build and start PostgreSQL, the FastAPI backend, and the Nginx frontend:

```bash
docker compose up --build -d
```

- Frontend: `http://localhost:8080`
- Backend health check: `http://localhost:8000/api/v1/health`

Stop the services with:

```bash
docker compose down
```
