"""Auto-fetch newly posted jobs from free external APIs (no key needed).

Sources:
- Remotive: https://remotive.com/api/remote-jobs (remote tech jobs)
- Arbeitnow: https://www.arbeitnow.com/api/job-board-api (EU/tech jobs)
- Greenhouse and Lever company boards (India jobs, incl. Hyderabad)

All network calls have timeouts and fail gracefully — the app never crashes
if an API is down. Deduplication is via Job.external_job_id.
"""
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None

from database.db import db
from database.models import Job
from utils.text_utils import extract_skills, preprocess_text

REMOTIVE_URL = "https://remotive.com/api/remote-jobs?limit={limit}"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"

HEADERS = {"User-Agent": "JobMatchAI/1.0 (+job-recommendation-system)"}
TIMEOUT = 20


def _strip_html(text):
    if not text:
        return ""
    text = re.sub(r"<script.*?</script>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _parse_date(value):
    if not value:
        return datetime.utcnow()
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc).replace(tzinfo=None)
        s = str(value).strip().replace("Z", "+00:00")
        # Remotive: "2026-08-30T12:00:00" / with offset
        dt = datetime.fromisoformat(s)
        return dt.replace(tzinfo=None)
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value)[:19], fmt)
        except Exception:
            continue
    return datetime.utcnow()


def _skills_for(title, description, tags):
    tags = [str(t).strip() for t in (tags or []) if str(t).strip()]
    found = extract_skills(f"{title} {description} {' '.join(tags)}")
    if not found and tags:
        # Fall back to raw tags so the job still has keywords for matching.
        found = [t.title() for t in tags[:8]]
    return json.dumps(found[:12])


def _fetch_json(url):
    if requests is None:
        raise RuntimeError("The 'requests' package is required for job fetching.")
    resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def _fetch_json_params(url, params):
    """Same as _fetch_json but with query params (repeated keys allowed)."""
    if requests is None:
        raise RuntimeError("The 'requests' package is required for job fetching.")
    resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def fetch_remotive(limit=50):
    """Fetch and normalize jobs from Remotive. Returns list of dicts."""
    data = _fetch_json(REMOTIVE_URL.format(limit=max(1, min(limit, 100))))
    jobs = data.get("jobs", []) if isinstance(data, dict) else []
    normalized = []
    for j in jobs:
        title = (j.get("title") or "Remote Specialist").strip()
        desc = _strip_html(j.get("description") or "")[:4000]
        tags = j.get("tags") or []
        normalized.append({
            "external_job_id": f"remotive-{j.get('id')}",
            "category": (j.get("category") or (tags[0] if tags else "General")).strip() or "General",
            "job_title": title,
            "job_description": desc or title,
            "job_skill_set": _skills_for(title, desc, tags),
            "location": (j.get("candidate_required_location") or "Remote").strip() or "Remote",
            "salary_range": (j.get("salary") or "Competitive").strip() or "Competitive",
            "company_name": (j.get("company_name") or "Remote Employer").strip(),
            "posted_date": _parse_date(j.get("publication_date")),
            "job_url": (j.get("url") or "").strip() or None,
        })
    return normalized


def fetch_arbeitnow(limit=50):
    """Fetch and normalize jobs from Arbeitnow. Returns list of dicts."""
    data = _fetch_json(ARBEITNOW_URL)
    items = data.get("data", []) if isinstance(data, dict) else []
    normalized = []
    for j in items[: max(1, limit)]:
        title = (j.get("title") or "Specialist").strip()
        desc = _strip_html(j.get("description") or "")[:4000]
        tags = j.get("tags") or j.get("job_types") or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        normalized.append({
            "external_job_id": f"arbeitnow-{j.get('slug') or j.get('title')}",
            "category": (tags[0] if tags else "General").strip() or "General",
            "job_title": title,
            "job_description": desc or title,
            "job_skill_set": _skills_for(title, desc, tags),
            "location": (j.get("location") or "Remote / EU").strip() or "Remote / EU",
            "salary_range": "Competitive",
            "company_name": (j.get("company_name") or "Verified Employer").strip(),
            "posted_date": _parse_date(j.get("created_at")),
            "job_url": (j.get("url") or "").strip() or None,
        })
    return normalized


def save_new_jobs(normalized_jobs):
    """Insert jobs that don't already exist; backfill URL on duplicates. Returns (added, skipped)."""
    added, skipped = 0, 0
    for n in normalized_jobs:
        if not n.get("external_job_id"):
            skipped += 1
            continue
        exists = Job.query.filter_by(external_job_id=n["external_job_id"]).first()
        if exists:
            if n.get("job_url") and not getattr(exists, "job_url", None):
                exists.job_url = n["job_url"]
            skipped += 1
            continue
        db.session.add(Job(
            external_job_id=n["external_job_id"],
            category=n.get("category") or "General",
            job_title=n.get("job_title") or "Specialist",
            job_description=n.get("job_description") or "",
            job_skill_set=n.get("job_skill_set") or "[]",
            location=n.get("location") or "Remote",
            salary_range=n.get("salary_range") or "Competitive",
            company_name=n.get("company_name") or "Verified Employer",
            posted_date=n.get("posted_date") or datetime.utcnow(),
            job_url=n.get("job_url"),
            is_active=True,
        ))
        added += 1
        if added % 50 == 0:
            db.session.commit()
    db.session.commit()
    return added, skipped


# --- India / Hyderabad: public company career boards (no API key needed) -------
# Greenhouse and Lever publish each employer's open roles as a public JSON feed.
# To add an employer, append its board name (the last part of its careers URL).
GREENHOUSE_URL = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
LEVER_URL = "https://api.lever.co/v0/postings/{board}"

COMPANY_BOARDS = [
    ("greenhouse", "highradius", "HighRadius"),
    ("greenhouse", "zenoti", "Zenoti"),
    ("greenhouse", "zscaler", "Zscaler"),
    ("greenhouse", "databricks", "Databricks"),
    ("greenhouse", "mongodb", "MongoDB"),
    ("greenhouse", "okta", "Okta"),
    ("greenhouse", "rubrik", "Rubrik"),
    ("greenhouse", "purestorage", "Pure Storage"),
    ("greenhouse", "inmobi", "InMobi"),
    ("greenhouse", "stripe", "Stripe"),
    ("greenhouse", "gitlab", "GitLab"),
    ("greenhouse", "hackerrank", "HackerRank"),
    ("lever", "zeta", "Zeta"),
    ("lever", "meesho", "Meesho"),
    ("lever", "cred", "CRED"),
    ("lever", "mindtickle", "Mindtickle"),
    ("lever", "hevodata", "Hevo Data"),
]

# Word boundaries matter: "Indiana" must not count as India.
INDIA_PATTERN = re.compile(
    r"\b(india|hyderabad|bengaluru|bangalore|pune|chennai|mumbai|delhi|noida|gurgaon|gurugram)\b",
    re.IGNORECASE,
)
HYDERABAD_PATTERN = re.compile(r"\bhyderabad\b", re.IGNORECASE)

# First match wins, so the more specific roles come first.
CATEGORY_RULES = [
    ("Data", r"\bdata (scien|analy|engineer)|machine learning|\bml\b|\bai\b|analytics"),
    ("Design", r"\bdesigner\b|\bux\b|\bui\b"),
    ("Product", r"product (manager|management|owner)"),
    ("Sales", r"\bsales\b|account (executive|manager|director)|business development|pre-?sales"),
    ("Marketing", r"marketing|\bseo\b|content|brand"),
    ("HR", r"\bhr\b|human resources|recruit|talent|people (partner|operations)"),
    ("Finance", r"financ|account(ant|ing)|payroll|\btax\b|audit"),
    ("Customer Support", r"support|customer (success|service|experience)|implementation|onboarding"),
    ("Engineering", r"engineer|developer|architect|devops|\bsre\b|\bqa\b|software|security|technical"),
]


def _category_for(title, department):
    for text in (title, department):
        for name, pattern in CATEGORY_RULES:
            if re.search(pattern, text or "", re.IGNORECASE):
                return name
    return "Operations"


def _html_to_text(markup):
    """Convert posting HTML to plain text, keeping paragraph and list breaks."""
    text = html.unescape(markup or "")
    text = re.sub(r"<(script|style).*?</\1>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<li[^>]*>", "\n\u2022 ", text, flags=re.IGNORECASE)
    text = re.sub(r"<br\s*/?>|</(p|div|h[1-6]|ul|ol)>", "\n", text, flags=re.IGNORECASE)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = re.sub(r"[^\S\n]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def _board_job(external_id, company, title, department, location, body, posted, url):
    title = (title or "Specialist").strip()
    # Lead with the Indian office when a posting lists several places
    parts = [p.strip() for p in re.split(r"\s*[;|/]\s*", location) if p.strip()]
    parts.sort(key=lambda p: (not HYDERABAD_PATTERN.search(p), not INDIA_PATTERN.search(p)))
    return {
        "external_job_id": external_id,
        "category": _category_for(title, department),
        "job_title": title[:255],
        "job_description": body[:6000] or title,
        "job_skill_set": _skills_for(title, body, []),
        "location": "; ".join(parts)[:120],
        "salary_range": "Competitive",
        "company_name": company,
        "posted_date": _parse_date(posted),
        "job_url": (url or "").strip() or None,
    }


def _greenhouse_jobs(board, company, wanted):
    data = _fetch_json_params(GREENHOUSE_URL.format(board=board), {"content": "true"})
    found = []
    for j in data.get("jobs", []):
        location = ((j.get("location") or {}).get("name") or "").strip()
        if not wanted.search(location):
            continue
        departments = " ".join(d.get("name") or "" for d in (j.get("departments") or []))
        found.append(_board_job(
            f"greenhouse-{j.get('id')}", company, j.get("title"), departments, location,
            _html_to_text(j.get("content")), j.get("first_published") or j.get("updated_at"),
            j.get("absolute_url"),
        ))
    return found


def _lever_jobs(board, company, wanted):
    found = []
    for j in _fetch_json_params(LEVER_URL.format(board=board), {"mode": "json"}):
        categories = j.get("categories") or {}
        places = categories.get("allLocations") or [categories.get("location") or ""]
        location = "; ".join(p for p in places if p)
        if not wanted.search(location):
            continue
        sections = "".join(
            f"<p>{s.get('text', '')}</p>{s.get('content', '')}" for s in (j.get("lists") or [])
        )
        body = "\n".join(filter(None, [(j.get("descriptionPlain") or "").strip(), _html_to_text(sections)]))
        created = j.get("createdAt")
        found.append(_board_job(
            f"lever-{j.get('id')}", company, j.get("text"),
            f"{categories.get('department') or ''} {categories.get('team') or ''}", location,
            body, created / 1000 if created else None, j.get("hostedUrl"),
        ))
    return found


def fetch_company_boards(limit=50, hyderabad_only=False):
    """Fetch Indian openings from the company boards, Hyderabad roles first.

    Employers take turns so that one large board cannot fill the whole limit.
    One unavailable board is skipped; an error is raised only if all of them fail.
    """
    wanted = HYDERABAD_PATTERN if hyderabad_only else INDIA_PATTERN
    readers = {"greenhouse": _greenhouse_jobs, "lever": _lever_jobs}

    def read(entry):
        provider, board, company = entry
        try:
            return readers[provider](board, company, wanted), None
        except Exception as e:
            return [], f"{company}: {e}"

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(read, COMPANY_BOARDS))

    failures = [error for _, error in results if error]
    if failures and len(failures) == len(results):
        raise RuntimeError(f"no company board could be reached ({failures[0]})")

    ranked = []
    for jobs, _ in results:
        jobs.sort(key=lambda n: n["posted_date"], reverse=True)
        turns = {True: 0, False: 0}
        for job in jobs:
            elsewhere = not HYDERABAD_PATTERN.search(job["location"])
            ranked.append(((elsewhere, turns[elsewhere]), job))
            turns[elsewhere] += 1
    ranked.sort(key=lambda pair: pair[0])
    return [job for _, job in ranked[: max(1, limit)]]


def fetch_and_store(source="all", limit=50):
    """Fetch from the selected API(s) and store. Returns dict summary. Never raises.

    source: all | remotive | arbeitnow | india | hyderabad (Hyderabad only)
    """
    summary = {"added": 0, "skipped": 0, "errors": [], "sources": []}
    jobs = []
    if source in ("all", "remotive"):
        try:
            jobs += fetch_remotive(limit=limit)
            summary["sources"].append("remotive")
        except Exception as e:
            summary["errors"].append(f"Remotive failed: {e}")
    if source in ("all", "arbeitnow"):
        try:
            jobs += fetch_arbeitnow(limit=limit)
            summary["sources"].append("arbeitnow")
        except Exception as e:
            summary["errors"].append(f"Arbeitnow failed: {e}")
    if source in ("all", "india", "hyderabad", "themuse"):  # "themuse": old name for india
        label = "hyderabad" if source == "hyderabad" else "india"
        try:
            jobs += fetch_company_boards(limit=limit, hyderabad_only=label == "hyderabad")
            summary["sources"].append(label)
        except Exception as e:
            summary["errors"].append(f"India company boards failed: {e}")
    if jobs:
        try:
            added, skipped = save_new_jobs(jobs)
            summary["added"] = added
            summary["skipped"] = skipped
        except Exception as e:
            db.session.rollback()
            summary["errors"].append(f"DB save failed: {e}")
    summary["fetched"] = len(jobs)
    return summary
