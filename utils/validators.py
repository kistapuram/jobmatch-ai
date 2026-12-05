import re

def validate_email(email):
    """Validates email format using regex."""
    if not email:
        return False
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_password(password):
    """
    Validates password strength.
    Requires at least 6 characters.
    """
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long."
    return True, ""
