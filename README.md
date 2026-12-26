# Orato AI

Orato AI is a speech intelligence and communication coaching platform that helps users evaluate their speaking skills, practice different communication scenarios, and track their progress over time.

Users can record their voice or upload audio files to receive speech transcriptions, detailed communication scores, acoustic analysis, and AI-powered coaching feedback. The platform also supports multilingual speech recognition, personalized practice, and downloadable PDF reports.

## Key Features

- **Audio Recording and Upload:** Record speech directly in the browser or upload WAV, MP3, M4A, OGG, and WEBM audio files.
- **Multilingual Transcription:** Uses Faster-Whisper for speech recognition with support for English, Telugu, Hindi, Tamil, and Kannada. Gemini audio transcription provides a fallback for Telugu script when required.
- **Five-Pillar Evaluation:** Evaluates communication skills using five weighted metrics:
  - Fluency – 22%
  - Clarity – 22%
  - Vocabulary – 16%
  - Acoustic Delivery – 22%
  - Grammar – 18%
- **AI Coaching:** Google Gemini generates structured feedback, strengths, improvement areas, sentence corrections, vocabulary suggestions, and practice recommendations. A deterministic local fallback is available when Gemini is unavailable.
- **Practice Modes:** Includes Free Speech, Interview Practice, Presentation Practice, and Daily Speaking Practice.
- **User Accounts and Demo Mode:** Supports account registration, login, and isolated user data. Demo Mode provides a separate sample workspace without requiring registration.
- **Analytics and Progress Tracking:** Displays performance trends, recurring weaknesses, practice activity, goals, and speaking progress.
- **Evaluation History:** Search, filter, review, and compare previous speaking evaluations.
- **Multilingual PDF Reports:** Generates downloadable reports with scores, coaching feedback, and transcripts, supporting English, Telugu, Hindi, Tamil, and Kannada.

## Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Recharts |
| Backend | Python, FastAPI, Pydantic |
| Database | SQLite, PostgreSQL, SQLAlchemy |
| Speech Recognition | Faster-Whisper |
| Audio Processing | NumPy, SoundFile, FFmpeg |
| AI Coaching | Google Gemini API |
| PDF Reports | ReportLab, Noto Sans Unicode |
| Deployment | Docker, Docker Compose, Nginx |

## Screenshots

### Dashboard

![Orato AI Dashboard](docs/screenshots/dashboard.png)

### Speech Evaluation Results

![Orato AI Evaluation Results](docs/screenshots/evaluation.png)

## Installation and Setup

### Prerequisites

- Python 3.11
- Node.js 18 or later
- npm
- FFmpeg

### 1. Clone the Repository

```bash
git clone https://github.com/vangalasowjanya006-bit/Orato-AI.git
cd Orato-AI
```

### 2. Set Up the Backend

Create and activate a virtual environment.

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Set Up the Frontend

```bash
cd frontend
npm install
cd ..
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env`.

**Windows (PowerShell):**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**

```bash
cp .env.example .env
```

Add your Gemini API key and configure the required environment variables in `.env`.

## Environment Variables

| Variable | Default / Example | Description |
|---|---|---|
| `APP_NAME` | `Orato AI` | Application name |
| `APP_ENV` | `development` | Application environment |
| `DEBUG` | `false` | Debug mode |
| `SECRET_KEY` | Your secret key | Authentication security |
| `AUTH_TOKEN_EXPIRE_HOURS` | `72` | Authentication session lifetime |
| `DEMO_MODE_ENABLED` | `true` | Enables Demo Mode |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed frontend origins |
| `DATABASE_URL` | `sqlite:///./data/orato.db` | Database connection |
| `WHISPER_MODEL_NAME` | `small` | Speech recognition model |
| `WHISPER_ENGINE` | `auto` | Transcription engine |
| `WHISPER_COMPUTE_TYPE` | `int8` | Whisper compute configuration |
| `PRELOAD_WHISPER` | `false` | Loads Whisper during startup |
| `GEMINI_API_KEY` | Your Gemini API key | AI coaching and Telugu transcription fallback |
| `GEMINI_MODEL` | `gemini-3-flash-preview` | Gemini model |
| `GEMINI_TIMEOUT_SECONDS` | `15` | Gemini request timeout |
| `AUDIO_UPLOAD_DIR` | `static/uploads` | Audio storage directory |
| `MAX_CONTENT_LENGTH` | `20971520` | Maximum upload size (20 MB) |
| `RETAIN_AUDIO_DEFAULT` | `true` | Default audio retention setting |
| `MODEL_CACHE_DIR` | `ai/models` | Speech model cache directory |
| `WEIGHT_FLUENCY` | `0.22` | Fluency scoring weight |
| `WEIGHT_CLARITY` | `0.22` | Clarity scoring weight |
| `WEIGHT_VOCABULARY` | `0.16` | Vocabulary scoring weight |
| `WEIGHT_DELIVERY` | `0.22` | Delivery scoring weight |
| `WEIGHT_GRAMMAR` | `0.18` | Grammar scoring weight |
| `LOG_LEVEL` | `INFO` | Logging level |
| `LOG_FORMAT` | `text` | Log output format |
| `LOG_FILE` | `logs/orato.log` | Log file location |
| `VITE_API_BASE_URL` | Empty locally | Optional backend URL for separate frontend hosting |

Keep API keys, `.env` files, database files, and other sensitive data out of version control.

## Running Locally

Start the backend from the project root:

```bash
python -m uvicorn backend.app.main:app --reload --port 8000
```

Open a second terminal and start the frontend:

```bash
cd frontend
npm run dev
```

Open the application:

**http://localhost:5173**

Create an account, log in, or choose **Continue as Demo** to explore the application.

## Running with Docker

Build and start the application using Docker Compose:

```bash
docker compose up --build -d
```

Once the containers are running:

| Service | URL |
|---|---|
| Frontend | http://localhost:8080 |
| Backend Health | http://localhost:8000/api/v1/health |

To stop the containers:

```bash
docker compose down
```
