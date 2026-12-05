"""Resume Match Score + ATS checker.

Computes a 0-100 score from parsed resume text without extra dependencies.
Categories: Contact (20), Sections (25), Content (25), Skills (20), ATS (10).
"""
import re


ACTION_VERBS = [
    "led", "developed", "built", "designed", "implemented", "managed",
    "created", "improved", "increased", "reduced", "automated", "launched",
    "delivered", "optimized", "collaborated", "mentored", "architected",
    "deployed", "tested", "analyzed",
]

SECTION_KEYWORDS = {
    "Experience": ["experience", "work history", "employment"],
    "Education": ["education", "degree", "university", "college", "bachelor", "master"],
    "Skills": ["skills", "tech stack", "technologies", "competencies"],
    "Summary": ["summary", "objective", "profile", "about me"],
    "Projects": ["projects", "portfolio", "open source"],
}


def _has(pattern, text):
    return re.search(pattern, text, re.IGNORECASE) is not None


def analyze_resume(resume_text, profile=None, extracted_skills=None):
    """Return dict with overall_score, grade, categories, issues, strengths, suggestions."""
    text = (resume_text or "").strip()
    lower = text.lower()
    words = re.findall(r"[A-Za-z0-9']+", text)
    word_count = len(words)

    if not text:
        return {
            "overall_score": 0,
            "grade": "F",
            "word_count": 0,
            "categories": [],
            "issues": ["No resume text found. Upload a text-based PDF, DOCX or TXT."],
            "strengths": [],
            "suggestions": ["Upload your resume to get an ATS score."],
        }

    issues = []
    strengths = []
    suggestions = []
    categories = []

    # ---- 1. Contact (20) ----
    contact_score = 0
    contact_checks = []
    has_email = _has(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    has_phone = _has(r"(\+?\d[\d\s\-().]{7,}\d)", text)
    has_linkedin = "linkedin" in lower
    has_github = "github" in lower or "portfolio" in lower

    if has_email:
        contact_score += 8
        contact_checks.append({"label": "Email address found", "passed": True})
    else:
        contact_checks.append({"label": "Add a professional email address", "passed": False})
        issues.append("Missing email address — recruiters and ATS parsers expect one.")
    if has_phone:
        contact_score += 6
        contact_checks.append({"label": "Phone number found", "passed": True})
    else:
        contact_checks.append({"label": "Add a phone number", "passed": False})
        issues.append("Missing phone number.")
    if has_linkedin:
        contact_score += 4
        contact_checks.append({"label": "LinkedIn profile linked", "passed": True})
        strengths.append("LinkedIn profile included.")
    else:
        contact_checks.append({"label": "Add LinkedIn URL", "passed": False})
        suggestions.append("Add your LinkedIn URL — hiring managers check it first.")
    if has_github:
        contact_score += 2
        contact_checks.append({"label": "Portfolio/GitHub linked", "passed": True})
    else:
        contact_checks.append({"label": "Add GitHub/portfolio link", "passed": False})
    categories.append({"name": "Contact Info", "score": contact_score, "max": 20, "checks": contact_checks})

    # ---- 2. Sections (25) ----
    section_score = 0
    section_checks = []
    found_sections = []
    for section, keywords in SECTION_KEYWORDS.items():
        found = any(k in lower for k in keywords)
        pts = 5
        if found:
            section_score += pts
            found_sections.append(section)
            section_checks.append({"label": f"{section} section found", "passed": True})
        else:
            section_checks.append({"label": f"Add {section} section", "passed": False})
    if len(found_sections) >= 4:
        strengths.append(f"Well-structured resume ({', '.join(found_sections)}).")
    else:
        missing = [s for s in SECTION_KEYWORDS if s not in found_sections]
        issues.append(f"Missing sections: {', '.join(missing)}.")
        suggestions.append("Use standard headings: Summary, Experience, Skills, Education, Projects — ATS systems look for these.")
    categories.append({"name": "Structure & Sections", "score": section_score, "max": 25, "checks": section_checks})

    # ---- 3. Content quality (25) ----
    content_score = 0
    content_checks = []
    # Length
    if 300 <= word_count <= 1200:
        content_score += 8
        content_checks.append({"label": f"Good length ({word_count} words)", "passed": True})
        strengths.append(f"Good resume length ({word_count} words).")
    elif word_count < 150:
        content_checks.append({"label": f"Too short ({word_count} words) — aim for 300+", "passed": False})
        issues.append(f"Resume is too short ({word_count} words). Aim for 300-800 words.")
        suggestions.append("Add bullet points under each role with impact and results.")
    elif word_count > 1500:
        content_score += 3
        content_checks.append({"label": f"Too long ({word_count} words) — trim to ~2 pages", "passed": False})
        issues.append("Resume is very long — recruiters skim for 7 seconds.")
        suggestions.append("Trim to 1-2 pages; keep only last 5-8 years of relevant work.")
    else:
        content_score += 5
        content_checks.append({"label": f"Length OK ({word_count} words)", "passed": True})

    bullet_count = len(re.findall(r"(^|\n)\s*[•\-\*\u25aa]\s+", text)) + len(re.findall(r"(^|\n)\s*\d+\.\s+", text))
    if bullet_count >= 5:
        content_score += 6
        content_checks.append({"label": f"Uses bullet points ({bullet_count})", "passed": True})
        strengths.append("Uses bullet points for readability.")
    else:
        content_checks.append({"label": "Use 5+ bullet points for achievements", "passed": False})
        suggestions.append("Use bullet points starting with action verbs (Built, Led, Improved...).")

    verbs_found = sum(1 for v in ACTION_VERBS if re.search(rf"\b{v}\b", lower))
    if verbs_found >= 3:
        content_score += 6
        content_checks.append({"label": f"Strong action verbs ({verbs_found})", "passed": True})
    else:
        content_checks.append({"label": "Add action verbs (Led, Built, Improved...)", "passed": False})
        issues.append("Few action verbs — achievements sound passive.")

    has_numbers = _has(r"\d+\s?[%+]|\$\s?\d+|\b\d+\s?(users|clients|projects|years|yrs|team|people)\b", lower)
    if has_numbers:
        content_score += 5
        content_checks.append({"label": "Quantified impact (numbers/%)", "passed": True})
        strengths.append("Quantifies impact with numbers.")
    else:
        content_checks.append({"label": "Quantify impact (e.g. +30%, 10k users)", "passed": False})
        suggestions.append("Add metrics: 'Reduced load time 40%', 'Led team of 5', 'Served 10k users'.")
    categories.append({"name": "Content Quality", "score": min(25, content_score), "max": 25, "checks": content_checks})

    # ---- 4. Skills (20) ----
    from utils.text_utils import extract_skills as _extract
    skills = list(extracted_skills or []) or _extract(text)
    # also count profile skills if passed via profile
    profile_skills = []
    if profile is not None and hasattr(profile, "get_skills_list"):
        try:
            profile_skills = profile.get_skills_list()
        except Exception:
            profile_skills = []
    all_skills = sorted({s for s in (skills + profile_skills) if s}, key=str.lower)
    if len(all_skills) >= 10:
        skills_score = 20
    elif len(all_skills) >= 6:
        skills_score = 15
    elif len(all_skills) >= 3:
        skills_score = 10
    elif len(all_skills) >= 1:
        skills_score = 5
    else:
        skills_score = 0
    skill_checks = [{"label": f"{len(all_skills)} detectable skills", "passed": len(all_skills) >= 5}]
    if len(all_skills) < 5:
        issues.append(f"Only {len(all_skills)} skills detected — ATS filters by keywords.")
        suggestions.append("Add a Skills section with comma-separated keywords (Python, React, AWS...).")
    else:
        strengths.append(f"{len(all_skills)} skills detected — good keyword coverage.")
    categories.append({"name": "Skills & Keywords", "score": skills_score, "max": 20, "checks": skill_checks})

    # ---- 5. ATS readability (10) ----
    ats_score = 10
    ats_checks = []
    special_ratio = len(re.findall(r"[^\w\s.,;:()/\-+@|•*'\"]", text)) / max(1, len(text))
    if special_ratio > 0.05:
        ats_score -= 3
        ats_checks.append({"label": "Avoid tables/graphics/odd symbols", "passed": False})
        issues.append("Unusual symbols detected — ATS parsers may garble tables and icons.")
        suggestions.append("Use a single-column layout, standard fonts, no text inside images.")
    else:
        ats_checks.append({"label": "ATS-friendly characters", "passed": True})
    if word_count > 0 and len(text) / max(1, word_count) > 12:
        ats_score -= 2
        ats_checks.append({"label": "Check for garbled PDF extraction", "passed": False})
        issues.append("Text extraction looks garbled — re-export resume as text-based PDF.")
    else:
        ats_checks.append({"label": "Clean text extraction", "passed": True})
    ats_score = max(0, ats_score)
    categories.append({"name": "ATS Readability", "score": ats_score, "max": 10, "checks": ats_checks})

    overall = contact_score + section_score + min(25, content_score) + skills_score + ats_score
    overall = max(0, min(100, overall))
    if overall >= 85:
        grade = "A"
    elif overall >= 70:
        grade = "B"
    elif overall >= 55:
        grade = "C"
    elif overall >= 40:
        grade = "D"
    else:
        grade = "F"

    return {
        "overall_score": overall,
        "grade": grade,
        "word_count": word_count,
        "skills_found": all_skills,
        "bullet_count": bullet_count,
        "categories": categories,
        "issues": issues[:6],
        "strengths": strengths[:5],
        "suggestions": suggestions[:6],
    }


def analyze_profile_resume(profile):
    """Score the resume attached to a profile. None when there's nothing to score.

    Shared by the Profile page and the Dashboard tile so both always agree.
    """
    if not profile or not getattr(profile, "parsed_resume_text", None):
        return None
    try:
        return analyze_resume(
            profile.parsed_resume_text,
            profile=profile,
            extracted_skills=profile.get_skills_list(),
        )
    except Exception:
        return None


def rewrite_bullets(profile, target_job=None, limit=6):
    """Ask Gemini to rewrite the resume's weakest bullet points.

    Returns (list_of_{'before','after'}, message). Needs GEMINI_API_KEY — without
    it the list is empty and the message explains why, so the page can say so.
    """
    from services import gemini_service

    text = (getattr(profile, "parsed_resume_text", "") or "").strip()
    if not text:
        return [], "Upload a resume first."
    if not gemini_service.is_enabled():
        return [], "AI bullet rewriting is currently not configured — your ATS score above still applies."

    role_line = ""
    if target_job is not None:
        role_line = (
            f"\nTarget role: {target_job.job_title} at {target_job.company_name or 'a company'}. "
            f"Required skills: {', '.join(target_job.get_skills_list()[:10]) or 'not stated'}."
        )

    prompt = f"""Rewrite the weakest bullet points from this resume.

RESUME TEXT
{text[:5000]}
{role_line}

Pick the {limit} weakest bullet points — the vague ones, the duty-listing ones,
the ones with no result. Return exactly one line per bullet, nothing else:

ORIGINAL BULLET || REWRITTEN BULLET

Rules for the rewrite:
- Start with a strong action verb, name the tool or skill used, end with the outcome.
- Keep it to one line, under 30 words.
- Never invent numbers, employers, or achievements that are not in the text. If the
  original has no metric, write it so a metric can be dropped in, do not fabricate one.
- Copy the ORIGINAL side verbatim from the resume so it can be found."""

    out = gemini_service.generate(
        prompt,
        system="You are a resume editor. You tighten bullet points without inventing facts.",
        max_tokens=1500,
        temperature=0.5,
    )
    if not out:
        return [], "AI assistant did not respond right now — the ATS score above still applies."

    pairs = []
    for line in out.splitlines():
        if "||" not in line:
            continue
        before, after = line.split("||", 1)
        before, after = before.strip(" -*\t"), after.strip(" -*\t")
        if before and after:
            pairs.append({"before": before, "after": after})
    if not pairs:
        return [], "Could not format AI suggestions — please try again."
    return pairs[:limit], ""


def generate_professional_bio(profile):
    """Generate a crisp 3-sentence professional summary using Gemini or template."""
    from services import gemini_service

    skills = profile.get_skills_list()[:10] if profile and hasattr(profile, "get_skills_list") else []
    title = (getattr(profile, "title", "") or "").strip() or "Software & AI Professional"
    exp = getattr(profile, "experience_years", 0) or 0
    resume_text = (getattr(profile, "parsed_resume_text", "") or "").strip()

    fallback = (
        f"{title} with {exp}+ years of experience building reliable, high-impact solutions"
        + (f" across {', '.join(skills[:5])}." if skills else ".")
        + " Focused on clean architecture, measurable outcomes, and cross-functional collaboration."
    )
    if not gemini_service.is_enabled():
        return fallback, "template"

    prompt = f"""Write a crisp 3-sentence professional resume summary (plain text, 50-80 words, no buzzword fluff).

Current Title: {title}
Years of Experience: {exp}
Skills: {', '.join(skills) or 'Not listed'}
Existing Bio: {(getattr(profile, 'bio', '') or '')[:400]}
Resume Excerpt: {resume_text[:1800]}

Only use facts present above; never invent companies or metrics."""

    out = gemini_service.generate(
        prompt,
        system="You are a concise executive resume writer.",
        max_tokens=1200,
        temperature=0.5,
    )
    if out:
        return out.strip(), "gemini"
    return fallback, "template"
