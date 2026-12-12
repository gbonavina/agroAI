from pwdlib import PasswordHash
import jwt

from datetime import datetime, timezone, timedelta
from app.core.config import settings

password_hash = PasswordHash.recommended()  

def hash_password(password: str) -> str:
    return password_hash.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)

def create_access_token(user_id: int) -> str:
    payload_dict = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes),
        "type": "access"
    }

    return jwt.encode(payload_dict, settings.secret_key, algorithm=settings.jwt_algorithm)

def create_refresh_token(user_id: int) -> str:
    payload_dict = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(settings.refresh_token_expire_days),
        "type": "refresh"
    }

    return jwt.encode(payload_dict, settings.secret_key, algorithm=settings.jwt_algorithm)