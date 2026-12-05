import os
from werkzeug.utils import secure_filename
from flask import current_app
from utils.text_utils import extract_text_from_file, extract_skills

class ResumeService:
    @staticmethod
    def allowed_file(filename):
        allowed = current_app.config.get('ALLOWED_EXTENSIONS', {'pdf', 'docx', 'txt'})
        return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed

    @staticmethod
    def save_and_parse_resume(file, user_id):
        if not file or file.filename == '':
            return False, "No file selected.", None, None

        if not ResumeService.allowed_file(file.filename):
            return False, "Invalid file format. Please upload PDF, DOCX, or TXT.", None, None

        filename = secure_filename(f"user_{user_id}_{file.filename}")
        upload_folder = current_app.config['UPLOAD_FOLDER']
        
        os.makedirs(upload_folder, exist_ok=True)
        file_path = os.path.join(upload_folder, filename)
        file.save(file_path)

        # Parse text content from uploaded file
        raw_text = extract_text_from_file(file_path)
        if not raw_text:
            return False, "We could not read text from that resume. Please upload a text-based PDF, DOCX, or TXT file.", None, None

        extracted_skills = extract_skills(raw_text)

        return True, f"Resume uploaded successfully. Found {len(extracted_skills)} skills and updated your recommendations.", filename, {
            'text': raw_text,
            'skills': extracted_skills
        }
