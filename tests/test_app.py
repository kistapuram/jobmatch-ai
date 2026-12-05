import io
import os
import tempfile
import unittest
from unittest import mock

os.environ["SKIP_AUTO_BOOTSTRAP"] = "1"

from app import create_app, seed_demo_account  # noqa: E402
from config import Config  # noqa: E402
from database.db import db  # noqa: E402
from database.models import Job, User  # noqa: E402
from services import job_ingest_service  # noqa: E402
from utils.text_utils import extract_skills  # noqa: E402
from services.recommendation_service import RecommendationService  # noqa: E402


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}


class JobMatchAppTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        TestConfig.MODEL_DIR = os.path.join(self.tmpdir.name, "models")
        TestConfig.TFIDF_VECTORIZER_PATH = os.path.join(TestConfig.MODEL_DIR, "tfidf.pkl")
        TestConfig.JOB_VECTORS_PATH = os.path.join(TestConfig.MODEL_DIR, "vectors.pkl")
        TestConfig.METADATA_PKL_PATH = os.path.join(TestConfig.MODEL_DIR, "meta.pkl")
        TestConfig.UPLOAD_FOLDER = os.path.join(self.tmpdir.name, "uploads")

        RecommendationService._vectorizer = None
        RecommendationService._job_vectors = None
        RecommendationService._job_ids = None

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

        with self.app.app_context():
            db.create_all()
            jobs = [
                Job(
                    external_job_id="test-1",
                    category="Engineering",
                    job_title="Senior Python & Flask Developer",
                    job_description="Build Python Flask REST APIs with PostgreSQL, Docker, and AWS.",
                    job_skill_set='["Python", "Flask", "PostgreSQL", "Docker", "AWS"]',
                    location="Remote",
                    salary_range="$130k - $160k",
                    company_name="CloudPulse AI",
                    is_active=True,
                ),
                Job(
                    external_job_id="test-2",
                    category="Data",
                    job_title="Machine Learning Engineer",
                    job_description="Train Scikit-Learn and PyTorch recommendation models in Python.",
                    job_skill_set='["Python", "Machine Learning", "Scikit-Learn", "PyTorch", "SQL"]',
                    location="Hyderabad, India",
                    salary_range="Competitive",
                    company_name="DataFlow Labs",
                    is_active=True,
                ),
                Job(
                    external_job_id="test-3",
                    category="Design",
                    job_title="Product Designer",
                    job_description="Lead UI/UX design systems in Figma for enterprise SaaS.",
                    job_skill_set='["Figma", "UI/UX", "Communication"]',
                    location="Remote",
                    company_name="StudioCraft",
                    is_active=True,
                ),
            ]
            db.session.add_all(jobs)
            db.session.commit()
            RecommendationService.train_and_save_model()
            seed_demo_account(self.app)

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
        self.tmpdir.cleanup()

    def test_public_pages_and_health(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn(b"Intelligence built into every step", home.data)
        self.assertIn(b"hero-3d", home.data)
        self.assertIn(b"hero3d.js", home.data)
        self.assertIn(b"landing.js", home.data)
        self.assertNotIn(b'class="glass-panel job-card"', home.data)

        for path in ("/about", "/jobs/", "/auth/login", "/auth/register"):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"GET {path} failed")

        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        payload = health.get_json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["active_jobs"], 3)

    def test_demo_login_and_core_flows(self):
        # Disable Gemini network call during offline unit tests
        prev_key = os.environ.pop("GEMINI_API_KEY", None)
        try:
            resp = self.client.post("/auth/demo", follow_redirects=True)
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b"Alex Rivera", resp.data)

            # Recommendations & details
            recs = self.client.get("/recommendations/")
            self.assertEqual(recs.status_code, 200)
            self.assertIn(b"Senior Python &amp; Flask Developer", recs.data)

            with self.app.app_context():
                job = Job.query.filter_by(external_job_id="test-1").first()
                job_id = job.id

            detail = self.client.get(f"/recommendations/details/{job_id}")
            self.assertEqual(detail.status_code, 200)
            self.assertIn(b"Personalized Fit", detail.data)

            # AI Coach fallback JSON
            coach = self.client.post(f"/recommendations/details/{job_id}/ai-coach")
            self.assertEqual(coach.status_code, 200)
            coach_data = coach.get_json()
            self.assertIn("summary", coach_data)
            self.assertTrue(coach_data["action_plan"])

            # Cover letter with tone
            cl = self.client.post(
                f"/jobs/{job_id}/cover-letter",
                data={"tone": "enthusiastic", "cover_note": "Built Flask APIs"},
            )
            self.assertEqual(cl.status_code, 200)
            self.assertIn(b"CloudPulse AI", cl.data)

            # Mock interview evaluation
            iv_fb = self.client.post(
                f"/jobs/{job_id}/interview-feedback",
                json={
                    "question": "Tell me about a Python API you built.",
                    "answer": "I designed and built a Flask REST API with PostgreSQL and Docker that reduced p95 latency by 40% for 20k users.",
                },
            )
            self.assertEqual(iv_fb.status_code, 200)
            fb_data = iv_fb.get_json()
            self.assertGreaterEqual(fb_data["score"], 7)

            # Bio draft
            bio_resp = self.client.post("/profile/generate-bio")
            self.assertEqual(bio_resp.status_code, 200)
            self.assertIn("bio", bio_resp.get_json())

            # Resume upload (TXT)
            sample_resume = (
                b"Jane Doe\njane@example.com | +1 555-123-4567 | linkedin.com/in/janedoe\n"
                b"SUMMARY\nPython backend developer.\n"
                b"EXPERIENCE\n- Built Flask APIs reducing latency by 30%.\n- Deployed Docker containers on AWS.\n"
                b"SKILLS\nPython, Flask, SQL, Docker, AWS, React, Git\nEDUCATION\nB.S. CS\nPROJECTS\nJobMatch\n"
            )
            up = self.client.post(
                "/profile/upload-resume",
                data={"resume": (io.BytesIO(sample_resume), "resume.txt")},
                content_type="multipart/form-data",
                follow_redirects=True,
            )
            self.assertEqual(up.status_code, 200)
            self.assertIn(b"Resume score:", up.data)

            # Tracker + Save toggle + Post job
            toggle = self.client.post(
                f"/saved-jobs/toggle/{job_id}",
                headers={"X-Requested-With": "XMLHttpRequest"},
            )
            self.assertEqual(toggle.status_code, 200)

            tracker = self.client.get("/tracker/")
            self.assertEqual(tracker.status_code, 200)

            post_job = self.client.post(
                "/jobs/post",
                data={
                    "job_title": "Backend Engineer",
                    "company_name": "RenderReady Inc",
                    "category": "Engineering",
                    "location": "Remote",
                    "skills": "Python, Flask, PostgreSQL",
                    "job_description": "Build resilient web services.",
                },
                follow_redirects=True,
            )
            self.assertEqual(post_job.status_code, 200)
            self.assertIn(b"Backend Engineer", post_job.data)
        finally:
            if prev_key is not None:
                os.environ["GEMINI_API_KEY"] = prev_key

    def test_register_and_login_flow(self):
        reg = self.client.post(
            "/auth/register",
            data={
                "username": "new_tester",
                "email": "tester@example.com",
                "password": "Password123",
                "confirm_password": "Password123",
            },
            follow_redirects=True,
        )
        self.assertEqual(reg.status_code, 200)
        with self.app.app_context():
            self.assertIsNotNone(User.query.filter_by(username="new_tester").first())

        login = self.client.post(
            "/auth/login",
            data={"username_or_email": "new_tester", "password": "Password123"},
            follow_redirects=True,
        )
        self.assertEqual(login.status_code, 200)
        self.assertIn(b"Good to see you", login.data)

    def test_india_boards_filter_and_rank_hyderabad_first(self):
        def fake(url, params):
            if "greenhouse" in url and "highradius" in url:
                return {"jobs": [
                    {"id": 1, "title": "Sales Executive", "location": {"name": "Indianapolis, Indiana"}},
                    {"id": 2, "title": "Backend Engineer", "location": {"name": "Pune, India"}},
                    {"id": 3, "title": "Python Developer", "location": {"name": "Hyderabad"},
                     "content": "&lt;p&gt;Python and SQL&lt;/p&gt;"},
                ]}
            raise RuntimeError("board offline")

        with mock.patch.object(job_ingest_service, "_fetch_json_params", side_effect=fake):
            jobs = job_ingest_service.fetch_company_boards(limit=10)
            only = job_ingest_service.fetch_company_boards(limit=10, hyderabad_only=True)

        self.assertEqual([j["job_title"] for j in jobs], ["Python Developer", "Backend Engineer"])
        self.assertEqual([j["job_title"] for j in only], ["Python Developer"])
        self.assertEqual(jobs[0]["job_description"], "Python and SQL")

    def test_go_language_is_not_confused_with_the_word(self):
        for text in ("A 3-6 month go-live period", "Ready to go and grow", "Own the go-to-market plan"):
            self.assertNotIn("Go", extract_skills(text), text)
        for text in ("Python, Go, Docker", "Services written in Go.", "Senior Go Developer", "golang"):
            self.assertIn("Go", extract_skills(text), text)


if __name__ == "__main__":
    unittest.main()
