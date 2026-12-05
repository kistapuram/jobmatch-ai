from database.models import UserProfile
from database.db import db

class ProfileService:
    @staticmethod
    def get_or_create_profile(user_id):
        profile = UserProfile.query.filter_by(user_id=user_id).first()
        if not profile:
            profile = UserProfile(user_id=user_id)
            db.session.add(profile)
            db.session.commit()
        return profile

    @staticmethod
    def update_profile(user_id, data):
        profile = ProfileService.get_or_create_profile(user_id)
        
        if 'full_name' in data:
            profile.full_name = data['full_name']
        if 'title' in data:
            profile.title = data['title']
        if 'bio' in data:
            profile.bio = data['bio']
        if 'location' in data:
            profile.location = data['location']
        if 'experience_years' in data:
            try:
                profile.experience_years = int(data['experience_years'])
            except (ValueError, TypeError):
                pass
        if 'education' in data:
            profile.education = data['education']
        if 'skills' in data:
            if isinstance(data['skills'], list):
                profile.set_skills_list(data['skills'])
            elif isinstance(data['skills'], str):
                skills_arr = [s.strip() for s in data['skills'].split(',') if s.strip()]
                profile.set_skills_list(skills_arr)

        db.session.commit()
        return profile

    @staticmethod
    def calculate_profile_completion(profile):
        """Calculates a percentage score (0-100) based on filled profile fields."""
        if not profile:
            return 0
        
        score = 0
        fields = [
            (profile.full_name, 15),
            (profile.title, 15),
            (profile.bio, 15),
            (profile.location, 10),
            (profile.skills_raw, 25),
            (profile.resume_filename, 20)
        ]
        
        for val, weight in fields:
            if val and str(val).strip():
                score += weight
                
        return min(100, score)
