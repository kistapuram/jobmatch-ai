import os
import pickle
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from flask import current_app
from database.models import Job, UserProfile
from utils.text_utils import preprocess_text, extract_skills, normalize_skill

class RecommendationService:
    _vectorizer = None
    _job_vectors = None
    _job_ids = None

    @classmethod
    def load_model(cls):
        """Loads pre-trained TF-IDF vectorizer and job vectors if available."""
        vectorizer_path = current_app.config['TFIDF_VECTORIZER_PATH']
        job_vectors_path = current_app.config['JOB_VECTORS_PATH']
        metadata_path = current_app.config['METADATA_PKL_PATH']

        if os.path.exists(vectorizer_path) and os.path.exists(job_vectors_path):
            try:
                if os.path.getsize(vectorizer_path) == 0 or os.path.getsize(job_vectors_path) == 0:
                    return False
                with open(vectorizer_path, 'rb') as f:
                    cls._vectorizer = pickle.load(f)
                with open(job_vectors_path, 'rb') as f:
                    cls._job_vectors = pickle.load(f)
                if os.path.exists(metadata_path) and os.path.getsize(metadata_path) > 0:
                    with open(metadata_path, 'rb') as f:
                        cls._job_ids = pickle.load(f).get('job_ids', [])
                return True
            except Exception as e:
                print(f"Error loading pickle models: {e}")
                cls._vectorizer = None
                cls._job_vectors = None
                cls._job_ids = None
        return False

    @classmethod
    def train_and_save_model(cls):
        """Fits TF-IDF vectorizer on all jobs in the database and saves artifacts."""
        active_jobs = list(Job.query.filter_by(is_active=True).all())
        if len(active_jobs) == 0:
            print("No jobs found in DB to train model.")
            return False

        corpus = []
        job_ids = []
        for job in active_jobs:
            skills = ", ".join(job.get_skills_list())
            combined_text = f"{job.job_title} {job.category} {job.job_description} {skills}"
            corpus.append(preprocess_text(combined_text))
            job_ids.append(job.id)

        vectorizer = TfidfVectorizer(stop_words='english', max_features=5000, ngram_range=(1, 2))
        job_vectors = vectorizer.fit_transform(corpus)

        model_dir = current_app.config['MODEL_DIR']
        os.makedirs(model_dir, exist_ok=True)

        with open(current_app.config['TFIDF_VECTORIZER_PATH'], 'wb') as f:
            pickle.dump(vectorizer, f)
        with open(current_app.config['JOB_VECTORS_PATH'], 'wb') as f:
            pickle.dump(job_vectors, f)
        with open(current_app.config['METADATA_PKL_PATH'], 'wb') as f:
            pickle.dump({'job_ids': job_ids}, f)

        cls._vectorizer = vectorizer
        cls._job_vectors = job_vectors
        cls._job_ids = job_ids

        print(f"Successfully trained ML model on {len(active_jobs)} jobs!")
        return True

    @classmethod
    def get_recommendations_for_user(cls, user_profile, top_n=20):
        """
        Generates content-based job recommendations for a user profile
        using cosine similarity between candidate features and active jobs.
        """
        if not user_profile:
            return []

        resume_skills = extract_skills(user_profile.parsed_resume_text or '')
        profile_skills = user_profile.get_skills_list()
        user_skills = sorted({normalize_skill(skill) for skill in resume_skills + profile_skills}, key=str.lower)
        user_skills_text = " ".join(user_skills)
        combined_user_text = f"{user_profile.title or ''} {user_profile.bio or ''} {user_skills_text} {user_profile.parsed_resume_text or ''}"
        clean_user_text = preprocess_text(combined_user_text)

        if not clean_user_text.strip():
            recent_jobs = list(Job.query.filter_by(is_active=True).order_by(Job.posted_date.desc()).limit(top_n).all())
            return [{'job': job, 'score': 50, 'raw_score': 0.0, 'matched_skills': [],
                     'missing_skills': job.get_skills_list()[:3], 'skill_coverage': 0} for job in recent_jobs]

        if cls._vectorizer is None or cls._job_vectors is None:
            if not cls.load_model():
                cls.train_and_save_model()

        active_jobs = list(Job.query.filter_by(is_active=True).all())
        if len(active_jobs) == 0:
            return []

        if cls._vectorizer is not None and cls._job_vectors is not None and len(active_jobs) == cls._job_vectors.shape[0]:
            user_vec = cls._vectorizer.transform([clean_user_text])
            sim_scores = cosine_similarity(user_vec, cls._job_vectors).flatten()
        else:
            corpus = [clean_user_text] + [
                preprocess_text(f"{j.job_title} {j.category} {j.job_description} {' '.join(j.get_skills_list())}")
                for j in active_jobs
            ]
            vec = TfidfVectorizer(stop_words='english', max_features=3000)
            tfidf_mat = vec.fit_transform(corpus)
            user_vec = tfidf_mat[0:1]
            job_mats = tfidf_mat[1:]
            sim_scores = cosine_similarity(user_vec, job_mats).flatten()

        # Rank indices by score descending
        ranked_indices = np.argsort(sim_scores)[::-1]
        
        user_skills_lower = {normalize_skill(s).lower() for s in user_skills}

        scored_results = []
        for idx in ranked_indices:
            job = active_jobs[idx]
            raw_score = float(sim_scores[idx])

            job_skills = job.get_skills_list()
            matched_skills = []
            missing_skills = []

            for s in job_skills:
                if normalize_skill(s).lower() in user_skills_lower:
                    matched_skills.append(s)
                else:
                    missing_skills.append(s)

            # Skills listed on a job should materially affect its order. This
            # prevents a keyword-heavy description from outranking a role whose
            # requirements closely match the uploaded resume.
            skill_coverage = len(matched_skills) / len(job_skills) if job_skills else 0
            combined_score = (raw_score * 0.65) + (skill_coverage * 0.35)
            match_percentage = min(99, max(0, round(combined_score * 100)))

            scored_results.append({
                'job': job,
                'score': match_percentage,
                'raw_score': round(raw_score, 4),
                'matched_skills': matched_skills,
                'missing_skills': missing_skills,
                'skill_coverage': round(skill_coverage * 100)
            })

        # Feedback loop: demote disliked jobs, boost liked categories.
        try:
            from database.models import JobFeedback
            user_id = getattr(user_profile, 'user_id', None)
            if user_id:
                fb = JobFeedback.query.filter_by(user_id=user_id).all()
                disliked = {f.job_id for f in fb if f.rating < 0}
                liked_cats = set()
                for f in fb:
                    if f.rating > 0:
                        for r in scored_results:
                            if r['job'].id == f.job_id:
                                liked_cats.add((r['job'].category or '').lower())
                for r in scored_results:
                    if r['job'].id in disliked:
                        r['score'] = max(0, r['score'] - 40)
                    elif (r['job'].category or '').lower() in liked_cats:
                        r['score'] = min(99, r['score'] + 8)
        except Exception:
            pass

        ranked = sorted(scored_results, key=lambda item: (item['score'], item['raw_score']), reverse=True)
        return ranked if top_n is None else ranked[:top_n]

    @classmethod
    def score_single_job(cls, user_profile, job):
        """Computes exact match score and skill breakdown for a specific job."""
        if not job:
            return None
        all_recs = cls.get_recommendations_for_user(user_profile, top_n=None)
        found = next((r for r in all_recs if r['job'].id == job.id), None)
        if found:
            return found
        return {
            'job': job,
            'score': 40,
            'raw_score': 0.0,
            'matched_skills': [],
            'missing_skills': job.get_skills_list(),
            'skill_coverage': 0,
        }

    @staticmethod
    def get_missing_skill_summary(recommendations, limit=6):
        """Returns the most frequently requested skills among recommended roles."""
        frequency = {}
        for recommendation in recommendations:
            for skill in recommendation['missing_skills']:
                key = normalize_skill(skill)
                frequency[key] = frequency.get(key, 0) + 1
        return [skill for skill, _ in sorted(frequency.items(), key=lambda item: (-item[1], item[0]))[:limit]]
