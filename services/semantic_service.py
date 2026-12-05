"""Optional SBERT semantic matching (graceful fallback to TF-IDF).

If `sentence-transformers` is installed, `semantic_scores()` returns cosine
similarities from `all-MiniLM-L6-v2`. Otherwise returns None and the app keeps
using the TF-IDF engine. Install with: pip install sentence-transformers
"""
_model = None


def semantic_scores(user_text, job_texts):
    try:
        from sentence_transformers import SentenceTransformer, util
    except ImportError:
        return None
    global _model
    try:
        if _model is None:
            _model = SentenceTransformer('all-MiniLM-L6-v2')
        user_emb = _model.encode(user_text, convert_to_tensor=True)
        job_emb = _model.encode(job_texts, convert_to_tensor=True)
        sims = util.cos_sim(user_emb, job_emb)[0]
        return [float(s) for s in sims]
    except Exception:
        return None
