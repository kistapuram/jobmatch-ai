"""Skill-gap analyzer + curated learning resources (no paid API needed)."""
from urllib.parse import quote_plus

# Curated docs for common skills. Anything not listed falls back to search links.
CURATED_DOCS = {
    "python": "https://docs.python.org/3/tutorial/",
    "java": "https://dev.java/learn/",
    "javascript": "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
    "typescript": "https://www.typescriptlang.org/docs/",
    "html": "https://developer.mozilla.org/en-US/docs/Web/HTML",
    "css": "https://developer.mozilla.org/en-US/docs/Web/CSS",
    "sql": "https://www.w3schools.com/sql/",
    "react": "https://react.dev/learn",
    "angular": "https://angular.dev/overview",
    "vue": "https://vuejs.org/guide/introduction.html",
    "node.js": "https://nodejs.org/en/learn/getting-started/introduction-to-nodejs",
    "django": "https://docs.djangoproject.com/en/5.0/intro/",
    "flask": "https://flask.palletsprojects.com/tutorial/",
    "spring boot": "https://spring.io/guides",
    "machine learning": "https://developers.google.com/machine-learning/crash-course",
    "deep learning": "https://www.deeplearningbook.org/",
    "data science": "https://www.kaggle.com/learn",
    "aws": "https://aws.amazon.com/training/",
    "azure": "https://learn.microsoft.com/en-us/training/azure/",
    "gcp": "https://cloud.google.com/learn/training",
    "docker": "https://docs.docker.com/get-started/",
    "kubernetes": "https://kubernetes.io/docs/tutorials/",
    "devops": "https://roadmap.sh/devops",
    "git": "https://git-scm.com/doc",
    "linux": "https://linuxjourney.com/",
    "agile": "https://www.atlassian.com/agile",
    "scrum": "https://www.scrum.org/resources/what-is-scrum",
    "project management": "https://www.pmi.org/",
    "tableau": "https://help.tableau.com/current/guides/get-started-tutorial/en-us/Quote_GSGUITableOfContents.htm",
    "power bi": "https://learn.microsoft.com/en-us/training/powerplatform/power-bi",
    "excel": "https://support.microsoft.com/en-us/excel",
    "rest api": "https://restfulapi.net/",
    "microservices": "https://microservices.io/",
    "spark": "https://spark.apache.org/docs/latest/",
    "hadoop": "https://hadoop.apache.org/docs/",
    "nosql": "https://www.mongodb.com/nosql-explained",
    "c++": "https://cplusplus.com/doc/tutorial/",
    "c#": "https://learn.microsoft.com/en-us/dotnet/csharp/tour-of-csharp/",
    "ci/cd": "https://about.gitlab.com/topics/ci-cd/",
    "communication": "https://www.coursera.org/courses?query=communication%20skills",
    "leadership": "https://www.coursera.org/courses?query=leadership",
}


def get_learning_resources(skill):
    """Return docs + free search links for a skill."""
    name = (skill or "").strip()
    key = name.lower()
    docs = CURATED_DOCS.get(key)
    q = quote_plus(f"{name} tutorial for beginners")
    q_course = quote_plus(f"{name} course")
    return {
        "skill": name.title() if name.islower() else name,
        "docs_url": docs,
        "coursera_url": f"https://www.coursera.org/search?query={q_course}",
        "youtube_url": f"https://www.youtube.com/results?search_query={q}",
        "roadmap_url": f"https://roadmap.sh/search?q={quote_plus(name)}",
    }


def build_skill_gap_plan(missing_freq, user_skills=None, limit=8):
    """missing_freq: dict {skill: count}. Returns ranked plan with priority + resources."""
    user_set = {str(s).lower() for s in (user_skills or [])}
    items = []
    for skill, count in (missing_freq or {}).items():
        if str(skill).lower() in user_set:
            continue
        if count >= 5:
            priority, level = "High demand", "high"
        elif count >= 3:
            priority, level = "Growing demand", "medium"
        else:
            priority, level = "Nice to have", "low"
        res = get_learning_resources(skill)
        items.append({
            "skill": res["skill"],
            "count": count,
            "priority": priority,
            "level": level,
            **res,
        })
    items.sort(key=lambda x: (-x["count"], x["skill"].lower()))
    return items[:limit]


def missing_frequency(recommendations):
    """Count missing skills across recommendation dicts."""
    from utils.text_utils import normalize_skill
    freq = {}
    display = {}
    for rec in recommendations or []:
        for s in rec.get("missing_skills", []):
            key = normalize_skill(s).lower()
            freq[key] = freq.get(key, 0) + 1
            display[key] = normalize_skill(s)
    return {display[k]: v for k, v in freq.items()}
