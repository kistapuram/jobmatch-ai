"""Cover letters, interview prep, AI mock interview evaluator, and career coaching.

Works fully offline with smart rule-based/template fallbacks. When GEMINI_API_KEY
is set, features upgrade seamlessly to Gemini AI.
"""
import re
from utils.text_utils import normalize_skill
from services import gemini_service
from utils.display import company as employer_name


COVER_TONES = {
    "professional": "polished, confident, and formal-modern",
    "enthusiastic": "warm, energetic, and mission-driven",
    "concise": "crisp, punchy, startup-friendly (under 180 words)",
    "executive": "strategic, leadership-focused, and outcome-oriented",
}


def _template_cover_letter(profile, job, cover_note="", tone="professional"):
    name = (profile.full_name if profile else "") or "Candidate"
    title = (profile.title if profile else "") or "motivated professional"
    skills = profile.get_skills_list() if profile and hasattr(profile, "get_skills_list") else []
    top_skills = ", ".join(skills[:5]) or "relevant skills"
    job_skills = job.get_skills_list()[:4] if hasattr(job, "get_skills_list") else []
    user_lower = {s.lower() for s in skills}
    matched = [s for s in job_skills if s.lower() in user_lower] or job_skills[:2]
    company = employer_name(job) or "your company"
    role = job.job_title or "this role"

    extra = f"\n\nAdditional note: {cover_note.strip()}" if (cover_note or "").strip() else ""
    opener = (
        f"I am thrilled to apply for the {role} position at {company}."
        if tone == "enthusiastic"
        else f"I am writing to express my strong interest in the {role} role at {company}."
    )
    return (
        f"Dear Hiring Manager at {company},\n\n"
        f"{opener} As a {title}, I bring hands-on experience with {top_skills}, "
        f"which aligns closely with your requirements."
        f"{(' In particular, my background in ' + ', '.join(matched) + ' maps directly to what your team needs.') if matched else ''}\n\n"
        f"Key Highlights:\n"
        f"- Core technical & domain stack: {top_skills}\n"
        f"- Experience: {(profile.experience_years if profile and profile.experience_years else 'growing')} years, "
        f"based in {(profile.location if profile and profile.location else 'a flexible location')}\n"
        f"- Focus: Delivering measurable impact and collaborating seamlessly with cross-functional teams at {company}.{extra}\n\n"
        f"Thank you for your time and consideration. I would welcome the opportunity to discuss how I can contribute to {company}.\n\n"
        f"Sincerely,\n{name}"
    )


def generate_cover_letter(profile, job, cover_note="", tone="professional"):
    """Gemini-written letter when a key is configured, template otherwise.

    Returns (letter_text, source) where source is 'gemini' or 'template'.
    """
    tone_key = tone if tone in COVER_TONES else "professional"
    fallback = _template_cover_letter(profile, job, cover_note, tone=tone_key)
    if not gemini_service.is_enabled():
        return fallback, "template"

    skills = profile.get_skills_list() if profile and hasattr(profile, "get_skills_list") else []
    job_skills = job.get_skills_list()[:8] if hasattr(job, "get_skills_list") else []
    resume_excerpt = ((profile.parsed_resume_text if profile else "") or "")[:1200]
    prompt = f"""Write a cover letter for this application.

TONE: {COVER_TONES[tone_key]}

CANDIDATE
Name: {(profile.full_name if profile else '') or 'the candidate'}
Current title: {(profile.title if profile else '') or 'not stated'}
Years of experience: {(profile.experience_years if profile else 0) or 0}
Location: {(profile.location if profile else '') or 'not stated'}
Skills: {', '.join(skills[:15]) or 'not stated'}
Summary: {((profile.bio if profile else '') or '')[:600]}
Resume highlights: {resume_excerpt or 'not provided'}

ROLE
Title: {job.job_title}
Company: {employer_name(job) or 'the company'}
Location: {job.location or 'not stated'}
Required skills: {', '.join(job_skills) or 'not stated'}
Description: {(job.job_description or '')[:1800]}

EXTRA POINT THE CANDIDATE WANTS INCLUDED: {(cover_note or '').strip() or 'none'}

Rules:
- 180-280 words (or shorter if tone is concise), 3 crisp paragraphs, plain text (no markdown, no placeholders like [X]).
- Open by naming the role and company. Connect the candidate's real skills to the listed requirements. Close with a clear call to connect.
- Only use facts given above. Never invent employers, degrees, or metrics.
- Sign off with the candidate's name."""

    text = gemini_service.generate(
        prompt,
        system="You are a concise career writer. You produce ready-to-send cover letters and never fabricate experience.",
        max_tokens=1400,
    )
    if text:
        return text, "gemini"
    return fallback, "template"


INTERVIEW_QUESTIONS = {
    "general": [
        ("Tell me about yourself.", "2-min pitch: background, 2 strengths with proof, why this role."),
        ("Why this company?", "Mention their product/mission + how your skills map to 2 listed requirements."),
        ("Describe a challenging project.", "Use STAR: Situation, Task, Action, quantified Result."),
    ],
}

SKILL_QUESTIONS = {
    "python": ("Explain list vs dict vs set in Python.", "Give time-complexity + one real use case each."),
    "javascript": ("Explain closures and async/await.", "Show a short example + error-handling with try/catch."),
    "react": ("How do hooks replace class lifecycle?", "Explain useState/useEffect + a data-fetch example."),
    "sql": ("Write a JOIN + GROUP BY query.", "Explain INNER vs LEFT JOIN and indexing basics."),
    "aws": ("How would you deploy this app on AWS?", "Mention EC2/ECS or Lambda, S3, RDS, IAM least-privilege."),
    "docker": ("What is a Dockerfile vs image vs container?", "Walk through build, tag, run + volume for data."),
    "machine learning": ("How do you prevent overfitting?", "Mention split, cross-validation, regularization, more data."),
    "project management": ("How do you handle shifting deadlines?", "Prioritize, re-scope with stakeholders, daily standups."),
    "communication": ("How do you handle disagreements?", "Listen, data over opinion, escalate with options."),
}


def _template_interview_kit(job, user_skills=None):
    """Returns (general_questions, skill_questions) for a job."""
    general = list(INTERVIEW_QUESTIONS["general"])
    skills = job.get_skills_list() if hasattr(job, "get_skills_list") else []
    kit = []
    for s in skills[:6]:
        key = normalize_skill(s).lower()
        if key in SKILL_QUESTIONS:
            q, tip = SKILL_QUESTIONS[key]
            kit.append({"skill": normalize_skill(s), "question": q, "tip": tip})
    if not kit:
        for s in skills[:3]:
            kit.append({
                "skill": normalize_skill(s),
                "question": f"What is your experience with {normalize_skill(s)}?",
                "tip": "Give one project example + one challenge you solved.",
            })
    return general, kit


def interview_kit(job, user_skills=None):
    """Role-specific Q&A from Gemini when available, curated bank otherwise.

    Returns (general, skill_qa, source).
    """
    general, kit = _template_interview_kit(job, user_skills)
    if not gemini_service.is_enabled():
        return general, kit, "template"

    job_skills = job.get_skills_list()[:10] if hasattr(job, "get_skills_list") else []
    prompt = f"""Write interview prep for this specific role.

Title: {job.job_title}
Company: {employer_name(job) or 'the company'}
Required skills: {', '.join(job_skills) or 'not stated'}
Description: {(job.job_description or '')[:1800]}

Return exactly 6 lines, nothing else. One question per line, in this format:
SKILL | QUESTION | ONE-SENTENCE ANSWER TIP

Cover the technical skills listed above plus one behavioural question relevant to
this role. Keep each tip under 25 words. Do not number the lines or use markdown."""

    text = gemini_service.generate(
        prompt,
        system="You are an interview coach. You write sharp, role-specific questions with practical answer tips.",
        max_tokens=1400,
        temperature=0.6,
    )
    if not text:
        return general, kit, "template"

    ai_kit = []
    for line in text.splitlines():
        parts = [p.strip(" -*\t") for p in line.split("|")]
        if len(parts) >= 3 and parts[1] and parts[2]:
            ai_kit.append({"skill": parts[0][:40] or "Role", "question": parts[1], "tip": parts[2]})
    if not ai_kit:
        return general, kit, "template"
    return general, ai_kit[:8], "gemini"


def _heuristic_interview_feedback(question, answer, job):
    text = (answer or "").strip()
    words = re.findall(r"[A-Za-z0-9']+", text)
    wc = len(words)
    lower = text.lower()

    score = 3
    strengths = []
    improvements = []

    if wc >= 45:
        score += 2
        strengths.append("Good depth and explanation length.")
    elif wc >= 20:
        score += 1
        improvements.append("Expand slightly with concrete context and trade-offs (aim for 50–120 words).")
    else:
        improvements.append("Answer is too brief — walk through the situation, your actions, and the outcome.")

    has_metric = bool(re.search(r"\d+\s?[%+]|\b\d+\s?(ms|sec|hours|days|users|clients|x)\b", lower))
    if has_metric:
        score += 2
        strengths.append("Includes quantified impact/metrics — interviewers love measurable outcomes.")
    else:
        improvements.append("Add a measurable result (e.g., latency reduced by 35%, 2x throughput, or time saved).")

    action_hits = sum(1 for v in ("built", "designed", "implemented", "led", "optimized", "debugged", "deployed", "automated") if v in lower)
    if action_hits >= 2:
        score += 2
        strengths.append("Uses strong ownership verbs showing what you personally built or drove.")
    else:
        improvements.append("Clarify your personal contribution using strong action verbs (Designed, Built, Optimized).")

    job_skills = [s.lower() for s in (job.get_skills_list() if job else [])]
    mentioned = [s for s in job_skills if s in lower]
    if mentioned:
        score += 1
        strengths.append(f"References relevant role skills ({', '.join(mentioned[:3])}).")
    elif job_skills:
        improvements.append(f"Tie your answer directly to the role's stack ({', '.join(job.get_skills_list()[:3])}).")

    score = max(1, min(10, score))
    verdict = "Strong interview answer" if score >= 8 else ("Solid foundation — sharpen with metrics" if score >= 6 else "Needs more STAR structure & detail")
    return {
        "score": score,
        "verdict": verdict,
        "strengths": strengths or ["Clear attempt at addressing the prompt."],
        "improvements": improvements or ["Practice delivering this out loud in under 90 seconds."],
        "sample_upgrade": "Structure your answer using STAR: briefly frame the problem, explain why you chose your technical approach, and close with the measurable impact.",
        "source": "heuristic",
    }


def evaluate_interview_answer(job, question, answer, profile=None):
    """Evaluate a candidate's mock interview answer using Gemini, with heuristic fallback."""
    answer_clean = (answer or "").strip()
    if len(answer_clean) < 5:
        return {
            "score": 1,
            "verdict": "Write an answer first",
            "strengths": [],
            "improvements": ["Type at least a couple of sentences explaining your approach or experience."],
            "sample_upgrade": "",
            "source": "heuristic",
        }

    fallback = _heuristic_interview_feedback(question, answer_clean, job)
    if not gemini_service.is_enabled():
        return fallback

    skills = profile.get_skills_list()[:10] if profile and hasattr(profile, "get_skills_list") else []
    prompt = f"""Evaluate this mock interview answer and return ONLY valid JSON.

ROLE: {job.job_title} at {employer_name(job) or 'Company'}
REQUIRED SKILLS: {', '.join(job.get_skills_list()[:8]) or 'General'}
CANDIDATE SKILLS: {', '.join(skills) or 'Not listed'}
QUESTION: {question}
CANDIDATE ANSWER: {answer_clean[:2000]}

Return JSON with this exact schema:
{{
  "score": <integer 1 to 10>,
  "verdict": "<short 4-7 word summary>",
  "strengths": ["<point 1>", "<point 2>"],
  "improvements": ["<actionable fix 1>", "<actionable fix 2>"],
  "sample_upgrade": "<one concise 2-3 sentence model answer tailored to this role>"
}}"""

    data = gemini_service.generate_json(
        prompt,
        system="You are a senior technical interviewer giving constructive, specific, encouraging feedback. Return valid JSON only.",
        max_tokens=1400,
        temperature=0.4,
    )
    if isinstance(data, dict) and isinstance(data.get("score"), (int, float)):
        return {
            "score": max(1, min(10, int(data["score"]))),
            "verdict": str(data.get("verdict") or "AI Review Complete")[:120],
            "strengths": [str(x) for x in (data.get("strengths") or [])[:3]],
            "improvements": [str(x) for x in (data.get("improvements") or [])[:3]],
            "sample_upgrade": str(data.get("sample_upgrade") or "")[:600],
            "source": "gemini",
        }
    return fallback


def generate_match_coach(profile, job, match_info):
    """Generate personalized AI career coaching for a specific job match."""
    matched = match_info.get("matched_skills", [])
    missing = match_info.get("missing_skills", [])
    score = match_info.get("score", 0)

    fallback = {
        "summary": (
            f"You have a {score}% match for {job.job_title} at {employer_name(job) or 'this employer'}, "
            f"driven by {len(matched)} aligned skills"
            + (f" ({', '.join(matched[:4])})." if matched else ".")
        ),
        "why_you_fit": [
            f"Direct overlap in {', '.join(matched[:4])}" if matched else "Transferable background from your profile and resume.",
            f"Your {getattr(profile, 'experience_years', 0) or 0} years of experience aligns with the role scope.",
        ],
        "action_plan": [
            f"Close top gaps first: focus on {', '.join(missing[:3])}." if missing else "Highlight your top matching projects at the top of your resume.",
            "Tailor 2–3 resume bullet points to mirror the exact phrasing in the job description.",
            "Generate a tailored cover letter and run 2 mock interview questions before applying.",
        ],
        "keywords_to_add": (missing[:5] or matched[:4]),
        "source": "heuristic",
    }

    if not gemini_service.is_enabled():
        return fallback

    user_skills = profile.get_skills_list()[:15] if profile and hasattr(profile, "get_skills_list") else []
    prompt = f"""Analyze this candidate-to-job match and return ONLY valid JSON.

CANDIDATE
Title: {getattr(profile, 'title', '') or 'Not set'}
Experience: {getattr(profile, 'experience_years', 0) or 0} years
Skills: {', '.join(user_skills) or 'None listed'}
Resume snippet: {(getattr(profile, 'parsed_resume_text', '') or '')[:1000]}

JOB
Title: {job.job_title} at {employer_name(job) or 'Company'}
Location: {job.location or 'Remote'}
Required skills: {', '.join(job.get_skills_list()[:10]) or 'Not listed'}
Matched skills: {', '.join(matched) or 'None'}
Missing skills: {', '.join(missing) or 'None'}
TF-IDF Match Score: {score}%
Description: {(job.job_description or '')[:1400]}

Return JSON with this exact schema:
{{
  "summary": "<2 sentence executive assessment of fit>",
  "why_you_fit": ["<strength 1>", "<strength 2>"],
  "action_plan": ["<concrete step 1>", "<concrete step 2>", "<concrete step 3>"],
  "keywords_to_add": ["<keyword 1>", "<keyword 2>", "<keyword 3>", "<keyword 4>"]
}}"""

    data = gemini_service.generate_json(
        prompt,
        system="You are an expert tech career coach. Be specific, practical, and honest without inventing candidate credentials.",
        max_tokens=1400,
        temperature=0.4,
    )
    if isinstance(data, dict) and data.get("summary"):
        return {
            "summary": str(data.get("summary", ""))[:500],
            "why_you_fit": [str(x) for x in (data.get("why_you_fit") or [])[:3]],
            "action_plan": [str(x) for x in (data.get("action_plan") or [])[:4]],
            "keywords_to_add": [str(x) for x in (data.get("keywords_to_add") or [])[:6]],
            "source": "gemini",
        }
    return fallback


def fit_badges(profile, job):
    """Heuristic salary-transparency + experience-fit badges (no ML training)."""
    badges = []
    salary = (job.salary_range or "").strip()
    if salary and salary.lower() not in ("competitive", ""):
        badges.append({"label": f"Pay: {salary}", "tone": "info"})
    else:
        badges.append({"label": "Pay not listed — ask early", "tone": "warn"})
    exp = getattr(profile, "experience_years", 0) or 0
    desc = f"{job.job_title} {job.job_description}".lower()
    senior = any(w in desc for w in ("senior", "lead", "principal", "architect", "manager"))
    junior = any(w in desc for w in ("junior", "intern", "entry", "graduate", "trainee"))
    if senior and exp >= 4:
        badges.append({"label": "Experience fit: strong", "tone": "good"})
    elif senior and exp < 2:
        badges.append({"label": "Senior role — stretch, show projects", "tone": "warn"})
    elif junior and exp <= 3:
        badges.append({"label": "Experience fit: strong", "tone": "good"})
    else:
        badges.append({"label": f"Your experience: {exp} yrs", "tone": "info"})
    return badges
