from pwdlib import PasswordHash
import jwt

import hashlib
import uuid

from datetime import datetime, timezone, timedelta
from app.core.config import settings
from app.services.exceptions import ExpiredSignature, InvalidToken

password_hash = PasswordHash.recommended()  

def hash_password(password: str) -> str:
    return password_hash.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)

def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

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
        "type": "refresh",
        "jti": str(uuid.uuid4()),
    }

    return jwt.encode(payload_dict, settings.secret_key, algorithm=settings.jwt_algorithm)

def decode_token(token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError:
        raise ExpiredSignature()
    except jwt.InvalidTokenError:
        raise InvalidToken()

    if payload.get("type") != expected_type:
        raise InvalidToken()

    return payload