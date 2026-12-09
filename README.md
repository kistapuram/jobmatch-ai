# JobMatch AI — Intelligent Job Recommendation & Career Coaching Platform

[![live demo](https://img.shields.io/badge/live%20demo-online-2ea44f?style=flat-square)](https://job-recommendation-system-dgfl.onrender.com) ![python](https://img.shields.io/badge/python-3.11-3776AB?style=flat-square&logo=python&logoColor=white) ![flask](https://img.shields.io/badge/flask-web%20app-000000?style=flat-square&logo=flask&logoColor=white) ![scikit--learn](https://img.shields.io/badge/scikit--learn-TF--IDF-F7931E?style=flat-square&logo=scikitlearn&logoColor=white) ![gemini](https://img.shields.io/badge/gemini-AI-4285F4?style=flat-square&logo=googlegemini&logoColor=white)

**Live demo:** <https://job-recommendation-system-dgfl.onrender.com>

*Hosted on a free plan: the first visit after a quiet spell can take up to a minute. Use **Try Live Demo** on the home page to explore with a sample candidate.*

An end-to-end AI job matching, ATS resume analysis, and career-coaching web application built with **Flask**, **SQLAlchemy**, **Scikit-Learn** (TF-IDF + Cosine Similarity), **Three.js**, and **Google Gemini AI**.

---

## Screenshots

<p align="center"><a href="https://job-recommendation-system-dgfl.onrender.com"><img src="docs/screenshots/01-home.png" alt="JobMatch AI home page" width="880"></a></p>

<table>
<tr><td width="50%" valign="top"><a href="docs/screenshots/02-resume-ats.png"><img src="docs/screenshots/02-resume-ats.png" alt="Profile and resume score"></a><br><sub><b>Profile and resume score</b>. Skills, a 100-point ATS resume score and what to fix.</sub></td><td width="50%" valign="top"><a href="docs/screenshots/04-mock-interview.png"><img src="docs/screenshots/04-mock-interview.png" alt="Interview practice"></a><br><sub><b>Interview practice</b>. Role-specific questions with STAR-style feedback.</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/03-tracker.png"><img src="docs/screenshots/03-tracker.png" alt="Application tracker"></a><br><sub><b>Application tracker</b>. Applied, reviewing, interview, offer and rejected stages.</sub></td><td></td></tr>
</table>

<sub>Screenshots use the Try Live Demo candidate profile.</sub>

## Key Capabilities

- **Hybrid ML Job Matching Engine**: Combines TF-IDF vectorization (`ngram_range=(1, 2)`) and cosine similarity with verified skill-coverage weighting (`0.65 * TF-IDF + 0.35 * skill_coverage`) and user feedback re-ranking (`Like` / `Not relevant`).
- **Resume Parser & 100-Point ATS Checker**: Extracts text and technical skills from PDF, DOCX, and TXT resumes, computes a 5-dimension ATS readiness score (Contact Info, Structure & Sections, Content Quality, Skills & Keywords, ATS Readability), and identifies specific fixes.
- **Gemini AI Career Suite** *(with local template/heuristic fallbacks)*:
  - **AI Career Coach**: Generates role-specific fit assessments, action plans, and resume keyword suggestions on match detail pages.
  - **Interactive Mock Interview Simulator**: Produces role-specific technical & behavioral questions and scores candidate answers (`1–10`) using the STAR framework.
  - **AI Cover Letter Studio**: Generates tone-configurable (`Professional`, `Enthusiastic`, `Concise`, `Executive`) cover letters with inline editing, copy, and `.txt` export.
  - **AI Resume Bullet Rewriter & Bio Drafter**: Tightens weak resume bullet points (optionally tailored to a target job) and drafts professional summaries.
- **Live Job Ingestion & Kanban Tracker**: Fetches fresh postings from Remotive, Arbeitnow, and public Greenhouse/Lever company boards (including Hyderabad and other Indian tech hubs), supports recruiter job posting, and tracks applications across `Applied → Reviewing → Interview → Offer → Rejected`.
- **One-Click Demo Account**: Instant recruiter showcase mode (`Try Live Demo`) pre-populated with a realistic candidate profile, resume analysis, matches, and tracked applications.

---

## Local Setup

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment**
   Copy `.env.example` to `.env` and set `GEMINI_API_KEY` (optional — local fallbacks work without it):
   ```bash
   cp .env.example .env
   ```

3. **Run the Application**
   ```bash
   python app.py
   ```
   On first run, the app automatically initializes the database, seeds 500 jobs + the demo showcase account, and trains the TF-IDF model. Access it at `http://127.0.0.1:5000`.

4. **Verify Gemini Integration (optional)**
   ```bash
   flask --app app check-gemini
   ```

---

## Deploy on Render

This project includes a root-level [`render.yaml`](render.yaml) Blueprint configured for a Python Web Service. The PostgreSQL database is hosted separately on [Neon](https://neon.tech).

### Step 1: Push Project to GitHub
Initialize Git inside this project directory (not a parent folder) and push to a GitHub repository:
```bash
git init
git add .
git commit -m "Deploy JobMatch AI"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```
*(Note: `.env`, `instance/*.db`, `models/*.pkl`, and oversized notebook CSVs are gitignored automatically.)*

### Step 2: Deploy Blueprint on Render
1. In the [Render Dashboard](https://dashboard.render.com), click **New → Blueprint**.
2. Connect your GitHub repository — Render automatically detects `render.yaml`.
3. Create a free project on [Neon](https://neon.tech), copy its connection string and paste it when prompted for `DATABASE_URL`. If it is left empty, the app uses SQLite, which Render's free plan wipes on every restart.
4. When prompted for `GEMINI_API_KEY`, paste your Gemini API key (`GEMINI_MODEL` is pre-set to `gemini-3.5-flash-lite`).
5. Click **Apply**. Render installs dependencies, runs `gunicorn`, and checks `/health`.

### Manual Render Web Service Settings (if not using Blueprint)
- **Root Directory:** *(leave blank)*
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT app:app`
- **Health Check Path:** `/health`
- **Environment Variables:** `PYTHON_VERSION=3.11.11`, `SECRET_KEY`, `DATABASE_URL` (Neon connection string), `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`

---

## Project Structure

- `app.py`: Flask app factory, idempotent startup bootstrap, seeders, and CLI commands (`init-db`, `train-model`, `fetch-jobs`, `check-gemini`, `make-admin`).
- `config.py`: Environment configuration, PostgreSQL/SQLite URI normalization, and connection pooling.
- `database/`: SQLAlchemy ORM models (`User`, `UserProfile`, `Job`, `SavedJob`, `JobApplication`, `JobFeedback`).
- `services/`: ML recommendation engine, Gemini AI client, career coaching & mock interview evaluator, ATS resume analyzer, skill-gap planner, and external job ingestion.
- `routes/`: Modular Flask blueprints (`main`, `auth`, `dashboard`, `jobs`, `recommendations`, `profile`, `saved_jobs`, `tracker`, `admin`).
- `templates/` & `static/`: Responsive light/dark UI, interactive Three.js hero scene, and client-side AJAX helpers.
