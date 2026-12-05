import re
import os
import pypdf

# Common technical and professional skills taxonomy
SKILLS_TAXONOMY = [
    "python", "java", "c++", "c#", "go", "rust", "javascript", "typescript", "html", "css", "sql", "nosql",
    "postgresql", "mysql", "mongodb", "redis", "snowflake", "dbt", "kafka",
    "react", "next.js", "angular", "vue", "tailwind css", "node.js", "express", "django", "flask", "fastapi", "spring boot",
    "graphql", "microservices", "rest api",
    "machine learning", "deep learning", "data science", "nlp", "llm", "generative ai", "langchain",
    "pytorch", "tensorflow", "scikit-learn", "pandas", "numpy", "big data", "hadoop", "spark", "hive",
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "devops", "ci/cd", "git", "linux",
    "human resources", "talent acquisition", "recruitment", "payroll", "employee relations",
    "performance management", "shrm", "hr policies", "compliance", "training & development",
    "project management", "product management", "agile", "scrum", "leadership", "communication", "problem solving",
    "analytical skills", "tableau", "power bi", "excel", "figma", "ui/ux", "cybersecurity"
]

# Common resume spellings mapped to the form used in the skills taxonomy. Keeping
# this in one place makes matching consistent for profile entries, resumes, and jobs.
SKILL_ALIASES = {
    "nodejs": "node.js", "node js": "node.js", "node.js": "node.js",
    "nextjs": "next.js", "next js": "next.js", "next.js": "next.js",
    "reactjs": "react", "react.js": "react", "react js": "react",
    "vuejs": "vue", "vue.js": "vue", "vue js": "vue",
    "tailwindcss": "tailwind css", "tailwind": "tailwind css",
    "restful api": "rest api", "restful apis": "rest api", "apis": "rest api",
    "ci cd": "ci/cd", "ci/cd": "ci/cd",
    "powerbi": "power bi", "power-bi": "power bi",
    "postgres": "postgresql", "psql": "postgresql",
    "sklearn": "scikit-learn", "scikit learn": "scikit-learn",
    "genai": "generative ai", "gen ai": "generative ai", "llms": "llm",
    "golang": "go", "ui ux": "ui/ux", "ux": "ui/ux",
}


def clean_mojibake(text):
    """Fixes common UTF-8/Windows-1252 encoding artifacts in CSV job postings."""
    if not text:
        return ""
    replacements = {
        "Â·": "•", "â€¢": "•", "â€“": "–", "â€”": "—",
        "â€™": "'", "â€˜": "'", "â€œ": '"', "â€\x9d": '"',
        "Â ": " ", "\xa0": " ",
    }
    out = str(text)
    for bad, good in replacements.items():
        out = out.replace(bad, good)
    return out

def preprocess_text(text):
    """
    Cleans raw text by removing punctuation, converting to lower case, 
    and standardizing whitespaces.
    """
    if not text:
        return ""
    # Convert to lower
    text = str(text).lower()
    # Remove HTML tags if any
    text = re.sub(r'<[^>]+>', ' ', text)
    # Remove special characters except letters, digits, and basic space
    text = re.sub(r'[^a-z0-9\s#\+]', ' ', text)
    # Normalize whitespaces
    text = re.sub(r'\s+', ' ', text).strip()
    return text

DISPLAY_NAMES = {
    "sql": "SQL", "nosql": "NoSQL", "html": "HTML", "css": "CSS",
    "aws": "AWS", "gcp": "GCP", "ci/cd": "CI/CD", "rest api": "REST API",
    "ui/ux": "UI/UX", "llm": "LLM", "nlp": "NLP", "shrm": "SHRM",
    "hr policies": "HR Policies", "node.js": "Node.js", "next.js": "Next.js",
    "power bi": "Power BI", "pytorch": "PyTorch", "tensorflow": "TensorFlow",
    "scikit-learn": "Scikit-Learn", "fastapi": "FastAPI", "graphql": "GraphQL",
    "devops": "DevOps", "mysql": "MySQL", "postgresql": "PostgreSQL",
    "mongodb": "MongoDB", "generative ai": "Generative AI", "langchain": "LangChain",
    "c++": "C++", "c#": "C#",
}


def extract_skills(text):
    """
    Extracts known skill keywords (including common aliases) from clean or raw text.
    """
    if not text:
        return []

    clean_t = preprocess_text(text)
    raw_lower = str(text).lower()
    extracted = []

    candidates = list(SKILLS_TAXONOMY) + list(SKILL_ALIASES.keys())
    for skill in candidates:
        normalized_skill = preprocess_text(skill)
        if not normalized_skill and skill not in {"c++", "c#"}:
            continue
        # C++ and C# need punctuation-aware matching; otherwise both would turn
        # into the single letter "c" and generate false positives.
        if skill == "go":
            found = GO_LANGUAGE.search(str(text))
        elif skill in {"c++", "c#"}:
            found = re.search(r'(?<!\w)' + re.escape(skill) + r'(?!\w)', raw_lower)
        else:
            pattern = r'\b' + re.escape(normalized_skill) + r'\b'
            found = re.search(pattern, clean_t)
        if found:
            extracted.append(normalize_skill(skill))

    return sorted(set(extracted), key=str.lower)


# "go" is also an everyday word, so it only counts when written like a language:
# in a skill list, or next to words such as "developer".
GO_LANGUAGE = re.compile(
    r'(?<![\w-])Go(?=\s*[,/)])'
    r'|[,/(]\s*[Gg]o(?=\s*(?:[,/).;]|\r?\n|$))'
    r'|\b(?:in|with|and|or) Go(?=\s*(?:[,/).;]|$))'
    r'|(?<![\w-])Go (?i:developer|engineer|programming|language|services)\b'
    r'|^\s*[Gg]o\s*$'
)


def normalize_skill(skill):
    """Returns a stable display name for a skill entered in any common form."""
    cleaned = str(skill or '').strip().lower()
    canonical = SKILL_ALIASES.get(cleaned, cleaned)
    return DISPLAY_NAMES.get(canonical, canonical.title())

def extract_text_from_file(file_path):
    """
    Extracts plaintext content from PDF, DOCX, or TXT file.
    """
    if not os.path.exists(file_path):
        return ""

    ext = file_path.rsplit('.', 1)[-1].lower()
    text = ""

    try:
        if ext == 'pdf':
            reader = pypdf.PdfReader(file_path)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        elif ext in ['txt']:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
        elif ext == 'docx':
            try:
                import docx
                doc = docx.Document(file_path)
                text = "\n".join([p.text for p in doc.paragraphs])
            except ImportError:
                text = "DOCX parser requires python-docx package."
    except Exception as e:
        print(f"Error extracting text from {file_path}: {e}")

    return text.strip()
