import random
import re
import secrets
import logging
from sqlalchemy.orm import Session
from app.database.models import User

logger = logging.getLogger("app.api.auth.id_generator")

def sanitize_handle_name(name: str) -> str:
    """
    Sanitize name for handle:
    - Lowercase
    - Keep only a-z (remove spaces, numbers, special chars)
    - If empty after sanitization, fallback to 'user'
    """
    if not name:
        return "user"
    
    clean = re.sub(r'[^a-z]', '', name.lower())
    return clean if clean else "user"

def generate_handle_id(db: Session, full_name: str = None, username: str = None) -> str:
    """
    Generates a unique handle: {name}{digits}@medbro
    - If username is provided, use it directly (lowercased)
    - If full_name is provided, sanitize it
    - Starts with 4 digits.
    - Scales to 5, 6, etc. if collisions occur.
    """
    if username:
        # Use username directly (already should be clean), just lowercase it
        base_name = username.lower()
    else:
        base_name = sanitize_handle_name(full_name) if full_name else "user"
    
    # Start with 4 digits
    digit_length = 4
    max_retries_per_level = 10 
    
    while True:
        for _ in range(max_retries_per_level):
            min_val = 10**(digit_length - 1)
            max_val = (10**digit_length) - 1
            digits = random.randint(min_val, max_val)
            
            candidate_id = f"{base_name}{digits}@medbro"
            
            # Check for uniqueness
            existing = db.query(User).filter(User.medbro_id == candidate_id).first()
            if not existing:
                return candidate_id
        
        # If we failed 10 times at this digit length, increase length
        digit_length += 1
        # Safety break (though highly unlikely to reach 20 digits)
        if digit_length > 10:
            return f"{base_name}{secrets.token_hex(4)}@medbro"

def ensure_medbro_id(db: Session, user: User) -> str:
    """
    Ensures a user has a valid MedBro ID.
    If missing or old format, generates/upgrades it and saves to DB.
    Returns the valid ID.
    """
    if user.medbro_id and not user.medbro_id.startswith("MED-") and "@medbro" in user.medbro_id:
        return user.medbro_id

    # Determine best base name
    base_name = user.username
    if user.profile and user.profile.full_name:
        base_name = user.profile.full_name
    
    new_id = generate_handle_id(db, full_name=base_name)
    
    if not user.medbro_id:
            logger.info(f"Generated missing MedBro ID for user {user.id}: {new_id}")
    else:
            logger.info(f"Upgrading MedBro ID for user {user.id}: {user.medbro_id} -> {new_id}")
            
    user.medbro_id = new_id
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return new_id
