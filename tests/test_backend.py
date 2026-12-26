import io
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

# Ensure project root is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Configure isolated temporary test SQLite database & upload dir BEFORE importing app
_TMP_DIR = tempfile.mkdtemp(prefix="orato_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TMP_DIR, 'test_orato.db').replace(os.sep, '/')}"
os.environ["AUDIO_UPLOAD_DIR"] = os.path.join(_TMP_DIR, "uploads")
os.environ["PRELOAD_WHISPER"] = "false"
os.environ["GEMINI_API_KEY"] = ""
os.environ["APP_ENV"] = "test"

from backend.app.config.settings import settings  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.services.audio_analysis import analyze_audio_acoustics  # noqa: E402
from backend.app.services.llm import generate_coach_feedback  # noqa: E402
from backend.app.services.practice import evaluate_answer_content, get_daily_topic, get_interview_questions  # noqa: E402
from backend.app.services.scorer import score_speech  # noqa: E402


def _make_wav_bytes(duration_sec: float = 4.0, sr: int = 16000) -> bytes:
    """Generates a valid voiced-like multi-harmonic WAV buffer with slight pauses."""
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    signal = 0.25 * np.sin(2 * np.pi * 165 * t) + 0.1 * np.sin(2 * np.pi * 330 * t)
    # Modulate amplitude envelope to resemble phrases & pauses
    env = np.ones_like(t)
    if duration_sec >= 3.0:
        env[int(sr * 1.4) : int(sr * 1.9)] = 0.0
    buf = io.BytesIO()
    sf.write(buf, (signal * env).astype(np.float32), sr, format="WAV")
    return buf.getvalue()


class TestOratoBackend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(settings.AUDIO_UPLOAD_DIR, exist_ok=True)
        cls.client_ctx = TestClient(app)
        cls.client = cls.client_ctx.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_ctx.__exit__(None, None, None)
        if os.path.exists(_TMP_DIR):
            shutil.rmtree(_TMP_DIR, ignore_errors=True)

    # 1. Startup & Health
    def test_01_root_and_health_endpoints(self):
        r_root = self.client.get("/")
        self.assertEqual(r_root.status_code, 200)
        self.assertEqual(r_root.json()["status"], "online")

        r_health = self.client.get("/api/v1/health")
        self.assertEqual(r_health.status_code, 200)
        data = r_health.json()
        self.assertEqual(data["status"], "online")
        self.assertEqual(data["database"], "healthy")
        self.assertIn("gemini_configured", data)
        self.assertIn("whisper_model", data)

    # 2. Upload Validation
    def test_02_audio_upload_validation(self):
        # Missing file
        self.assertEqual(self.client.post("/api/v1/upload").status_code, 422)

        # Invalid extension
        res = self.client.post("/api/v1/upload", files={"file": ("note.txt", io.BytesIO(b"abc"), "text/plain")})
        self.assertEqual(res.status_code, 400)
        self.assertIn("Unsupported audio format", res.json()["message"])

        # Invalid MIME
        res = self.client.post("/api/v1/upload", files={"file": ("bad.wav", io.BytesIO(b"x" * 200), "text/plain")})
        self.assertEqual(res.status_code, 400)
        self.assertIn("Invalid MIME type", res.json()["message"])

        # Filename too long
        res = self.client.post("/api/v1/upload", files={"file": ("a" * 120 + ".wav", io.BytesIO(b"x" * 200), "audio/wav")})
        self.assertEqual(res.status_code, 400)

        # Empty file
        res = self.client.post("/api/v1/upload", files={"file": ("empty.wav", io.BytesIO(b""), "audio/wav")})
        self.assertEqual(res.status_code, 400)

        # Too small / corrupted header
        res = self.client.post("/api/v1/upload", files={"file": ("tiny.wav", io.BytesIO(b"1234"), "audio/wav")})
        self.assertEqual(res.status_code, 400)

    # 3. Path traversal rejection on /analyze
    def test_03_analyze_rejects_invalid_file_id(self):
        res = self.client.post("/api/v1/analyze", json={"file_id": "../../etc/passwd"})
        self.assertEqual(res.status_code, 422)

        res_missing = self.client.post("/api/v1/analyze", json={"file_id": "deadbeef12345678"})
        self.assertEqual(res_missing.status_code, 404)

    # 4. Deterministic Scorer & Acoustic Engine
    def test_04_deterministic_scoring_and_short_speech(self):
        empty = score_speech("", 0.0)
        self.assertEqual(empty["overall"], 0)
        self.assertTrue(empty["insufficientSpeech"])

        short = score_speech("Hello there.", 1.5)
        self.assertTrue(short["insufficientSpeech"])
        self.assertGreaterEqual(short["overall"], 0)
        self.assertLessEqual(short["overall"], 100)

        wav_path = os.path.join(_TMP_DIR, "acoustic_probe.wav")
        with open(wav_path, "wb") as f:
            f.write(_make_wav_bytes(5.0))
        ac = analyze_audio_acoustics(wav_path)
        self.assertTrue(ac["measured"])
        self.assertGreater(ac["durationSeconds"], 4.5)
        self.assertIn("volumeConsistencyScore", ac)
        self.assertIn("waveformBars", ac)

        transcript = (
            "In my previous project, we designed a scalable data pipeline to process analytics faster. "
            "First, I audited our database queries and identified two critical bottlenecks. "
            "As a result, latency dropped significantly and stakeholders received reliable daily reports."
        )
        r1 = score_speech(transcript, 18.0, acoustic=ac)
        r2 = score_speech(transcript, 18.0, acoustic=ac)
        self.assertEqual(r1["overall"], r2["overall"])  # strictly deterministic
        self.assertEqual(r1["fluency"], r2["fluency"])
        self.assertEqual(r1["delivery"], r2["delivery"])
        self.assertGreaterEqual(r1["overall"], 60)
        self.assertIn("calculationSummary", r1["metrics"])

    # 5. Filler, Grammar, and Vocabulary Detection
    def test_05_filler_grammar_vocabulary_metrics(self):
        messy = (
            "Um, I am agree that like basically this is a very good thing, you know, "
            "and he don't never finish things things on time. Uh, really good stuff."
        )
        scored = score_speech(messy, 12.0)
        self.assertGreaterEqual(scored["fillerCount"], 4)
        self.assertGreaterEqual(scored["metrics"]["grammar"]["issueCount"], 2)
        self.assertGreater(len(scored["metrics"]["vocabulary"]["basicWords"]), 0)
        self.assertIn("filler_words", scored["weaknesses"])

    # 6. Gemini Coaching Validation & Fallback (mocked external HTTP)
    def test_06_gemini_coaching_validation_and_fallback(self):
        import asyncio

        sample_metrics = score_speech("Today I want to explain our API migration strategy clearly.", 4.5)["metrics"]
        scores = {"fluency": 80, "clarity": 85, "vocabulary": 78, "delivery": 75, "grammar": 90, "overall": 82}

        # Fallback when API key missing
        fb = asyncio.run(generate_coach_feedback("Today I want to explain.", scores, "Good", metrics=sample_metrics, api_key=""))
        self.assertEqual(fb["ai_source"], "fallback")
        self.assertTrue(len(fb["strengths"]) > 0)

        # Valid mocked Gemini response
        valid_gemini_json = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": (
                            '{"overall_assessment":"Clear opening statement with steady structure.",'
                            '"summary":"Well-paced introduction with focused vocabulary.",'
                            '"strengths":["Direct opening"],'
                            '"improvements":["Expand supporting evidence"],'
                            '"suggestions":["Add one measurable outcome"],'
                            '"sentence_corrections":[],'
                            '"vocabulary_alternatives":[],'
                            '"natural_rewrites":[],'
                            '"practice_recommendations":["Run a 60s follow-up drill"]}'
                        )
                    }]
                }
            }]
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = valid_gemini_json

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value.post.return_value = mock_resp

        with patch("backend.app.services.llm.httpx.AsyncClient", return_value=mock_client):
            ai_ok = asyncio.run(
                generate_coach_feedback("Today I want to explain.", scores, "Good", metrics=sample_metrics, api_key="fake-test-key")
            )
        self.assertEqual(ai_ok["ai_source"], "gemini")
        self.assertEqual(ai_ok["strengths"], ["Direct opening"])

        # Rate-limit (429) falls back cleanly
        mock_429 = MagicMock()
        mock_429.status_code = 429
        mock_client_429 = AsyncMock()
        mock_client_429.__aenter__.return_value.post.return_value = mock_429
        with patch("backend.app.services.llm.httpx.AsyncClient", return_value=mock_client_429):
            ai_rl = asyncio.run(
                generate_coach_feedback("Today I want to explain.", scores, "Good", metrics=sample_metrics, api_key="fake-test-key")
            )
        self.assertEqual(ai_rl["ai_source"], "fallback")
        self.assertIn("rate limit", ai_rl["ai_notice"].lower())

        # Malformed JSON falls back cleanly
        mock_bad = MagicMock()
        mock_bad.status_code = 200
        mock_bad.json.return_value = {"candidates": [{"content": {"parts": [{"text": "not json at all"}]}}]}
        mock_client_bad = AsyncMock()
        mock_client_bad.__aenter__.return_value.post.return_value = mock_bad
        with patch("backend.app.services.llm.httpx.AsyncClient", return_value=mock_client_bad):
            ai_bad = asyncio.run(
                generate_coach_feedback("Today I want to explain.", scores, "Good", metrics=sample_metrics, api_key="fake-test-key")
            )
        self.assertEqual(ai_bad["ai_source"], "fallback")

    # 7. Practice Modes Content Evaluation
    def test_07_practice_modes_helpers(self):
        self.assertGreater(len(get_interview_questions("HR")), 0)
        self.assertGreater(len(get_interview_questions("Technical")), 0)
        topic = get_daily_topic(mode="daily", target_weaknesses=["filler_words"])
        self.assertIn("title", topic)
        self.assertEqual(topic.get("targetWeakness"), "filler_words")

        short_ans = evaluate_answer_content("I worked hard.", "interview")
        self.assertEqual(short_ans["completeness"], "Incomplete")
        strong_ans = evaluate_answer_content(
            "When our API slowed down on a team project, I profiled the database queries and added an index. "
            "As a result, latency improved by 45% within two days for all users.",
            "interview",
        )
        self.assertEqual(strong_ans["completeness"], "Complete")
        self.assertTrue(strong_ans["hasResultMetric"])

    # 8. End-to-End Upload -> Analyze (mocked Whisper) -> History -> Compare -> Analytics -> Learning -> PDF -> Delete
    def test_08_end_to_end_pipeline_persistence_and_cleanup(self):
        mock_stt_1 = {
            "transcript": (
                "When I led the onboarding redesign project, um, we noticed users struggled during setup. "
                "I collaborated with design to simplify the flow and reduced completion time by 35 percent."
            ),
            "language": "English (Auto)",
            "duration": 14.0,
            "segments": [{"text": "When I led the onboarding redesign project", "startSec": 0.0, "endSec": 5.0}],
            "model": "mock-whisper",
        }
        mock_stt_2 = {
            "transcript": (
                "Today I am sharing our quarterly reliability update. First, uptime reached 99.9 percent. "
                "Next, we automated incident alerts. In summary, response times are faster and teams feel aligned."
            ),
            "language": "English (Selected)",
            "duration": 16.0,
            "segments": [{"text": "Today I am sharing our quarterly reliability update", "startSec": 0.0, "endSec": 6.0}],
            "model": "mock-whisper",
        }

        created_ids = []
        wav_bytes = _make_wav_bytes(4.0)

        for idx, (mode, stt_mock) in enumerate([("interview", mock_stt_1), ("daily", mock_stt_2)]):
            up = self.client.post("/api/v1/upload", files={"file": (f"sample_{idx}.wav", io.BytesIO(wav_bytes), "audio/wav")})
            self.assertEqual(up.status_code, 201)
            fid = up.json()["file_id"]

            with patch("backend.app.api.routes.transcribe_audio", return_value=stt_mock):
                res = self.client.post(
                    "/api/v1/analyze",
                    json={
                        "file_id": fid,
                        "language": "english" if idx == 1 else "auto",
                        "practice_mode": mode,
                        "topic": f"Test Topic {idx}",
                        "prompt_text": "Describe your experience with concrete metrics.",
                        "target_duration_seconds": 60,
                        "retain_audio": True,
                    },
                )
            self.assertEqual(res.status_code, 200)
            payload = res.json()
            self.assertEqual(payload["practiceMode"], mode)
            self.assertEqual(payload["aiSource"], "fallback")
            self.assertIsNotNone(payload["scores"]["content"])
            self.assertTrue(payload["audioAvailable"])
            created_ids.append(payload["id"])

        # History filtering & pagination
        hist = self.client.get("/api/v1/history/paged", params={"practice_mode": "interview", "page": 1, "page_size": 10})
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(hist.json()["total"], 1)

        # Comparison endpoint
        cmp_res = self.client.get("/api/v1/evaluations/compare", params={"id_a": created_ids[0], "id_b": created_ids[1]})
        self.assertEqual(cmp_res.status_code, 200)
        self.assertIn("deltas", cmp_res.json())

        # Audio playback stream
        aud = self.client.get(f"/api/v1/audio/{created_ids[0]}")
        self.assertEqual(aud.status_code, 200)

        # Analytics reflects exact DB count
        ana = self.client.get("/api/v1/analytics/summary")
        self.assertEqual(ana.status_code, 200)
        self.assertEqual(ana.json()["totalEvaluations"], 2)
        self.assertGreater(ana.json()["totalSpeakingSeconds"], 0)

        # Learning progress + Goals CRUD
        lp = self.client.get("/api/v1/learning/progress")
        self.assertEqual(lp.status_code, 200)
        self.assertEqual(lp.json()["dailyCompletedCount"], 1)

        g_create = self.client.post(
            "/api/v1/learning/goals",
            json={"title": "Boost clarity", "metric": "clarity", "target_value": 90},
        )
        self.assertEqual(g_create.status_code, 201)
        gid = g_create.json()["id"]
        self.assertEqual(self.client.patch(f"/api/v1/learning/goals/{gid}", json={"status": "achieved"}).status_code, 200)
        self.assertEqual(self.client.delete(f"/api/v1/learning/goals/{gid}").status_code, 200)

        # PDF generation returns real PDF bytes
        pdf_res = self.client.get(f"/api/v1/report/{created_ids[0]}/pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res.headers.get("content-type"), "application/pdf")
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))

        # Settings GET / PUT
        s_get = self.client.get("/api/v1/settings")
        self.assertEqual(s_get.status_code, 200)
        s_put = self.client.put("/api/v1/settings", json={"displayName": "Alex", "retainAudio": False})
        self.assertEqual(s_put.status_code, 200)
        self.assertEqual(s_put.json()["preferences"]["displayName"], "Alex")

        # Delete removes DB row AND associated audio file
        del_res = self.client.delete(f"/api/v1/history/{created_ids[0]}")
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.json()["audio_deleted"])
        self.assertEqual(self.client.get(f"/api/v1/report/{created_ids[0]}").status_code, 404)

        # Clean up second record
        self.client.delete(f"/api/v1/history/{created_ids[1]}")


if __name__ == "__main__":
    unittest.main()
