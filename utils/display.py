"""Presentation helpers: show imported job data cleanly without altering what is stored."""
import re

# Defaults applied at import time when the source had no value. They are not facts
# about the job, so the interface leaves them out.
PLACEHOLDERS = {'tech enterprise', 'competitive', 'remote / various', 'verified employer'}

ACRONYMS = {
    'ai', 'api', 'apis', 'aws', 'bi', 'ceo', 'cfo', 'chro', 'cio', 'cpa', 'crm', 'css', 'cto',
    'eeo', 'eeoc', 'erisa', 'erp', 'etl', 'fl', 'flsa', 'fmla', 'ada', 'gcp', 'hr', 'hris',
    'html', 'ii', 'iii', 'it', 'iv', 'kpi', 'kpis', 'ml', 'qa', 'saas', 'sap', 'shrm',
    'sla', 'sql', 'ui', 'ux', 'usa', 'vp', 'xml',
}
# "it" is far more often the pronoun than the department inside running text.
TEXT_ACRONYMS = ACRONYMS - {'it', 'ada'}


def _known(value):
    value = (value or '').strip()
    return '' if value.lower() in PLACEHOLDERS else value


def company(job):
    return _known(getattr(job, 'company_name', ''))


def location(job):
    return _known(getattr(job, 'location', ''))


def salary(job):
    return _known(getattr(job, 'salary_range', ''))


def _title_word(word):
    bare = word.strip('()[],.:;/').lower()
    if bare in ACRONYMS:
        return word.upper()
    return word[:1].upper() + word[1:]


def category_label(value):
    words = (value or '').replace('-', ' ').replace('_', ' ').split()
    return ' '.join(_title_word(w.lower() if w.isupper() else w) for w in words)


def skill_label(value):
    value = (value or '').strip()
    if value != value.lower():
        return value
    return ' '.join(_title_word(w) for w in value.split())


def readable(text):
    """Convert all-capitals postings to sentence case; leave normal text alone."""
    text = (text or '').replace('�', '•')
    text = re.sub(r'[ \t]*•[ \t]*', '\n• ', text).replace('**', '')
    letters = [c for c in text if c.isalpha()]
    if not letters or sum(c.isupper() for c in letters) / len(letters) < 0.7:
        return text.strip()
    text = text.lower()
    text = re.sub(r'(^|[.!?:]\s+|\n\W*)([a-z])', lambda m: m.group(1) + m.group(2).upper(), text)
    text = re.sub(r'\bi\b', 'I', text)
    return re.sub(
        r'\b[A-Za-z]+\b',
        lambda m: m.group(0).upper() if m.group(0).lower() in TEXT_ACRONYMS else m.group(0),
        text,
    ).strip()


def excerpt(text, length=160):
    flat = ' '.join(readable(text).split())
    if len(flat) <= length:
        return flat
    return flat[:length].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def register(app):
    app.jinja_env.filters.update(
        category_label=category_label, skill_label=skill_label,
        readable=readable, excerpt=excerpt,
    )
    app.jinja_env.globals.update(job_company=company, job_location=location, job_salary=salary)
