from __future__ import annotations

import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from src.api.config import settings

ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 24


def verify_telegram_login(data: dict[str, str], bot_token: str) -> bool:
    """Verify Telegram Login Widget data using HMAC-SHA256."""
    check_hash = data.pop("hash", "")
    data_check_arr = sorted(f"{k}={v}" for k, v in data.items())
    data_check_string = "\n".join(data_check_arr)

    secret_key = hashlib.sha256(bot_token.encode()).digest()
    computed_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    data["hash"] = check_hash  # restore

    if not hmac.compare_digest(computed_hash, check_hash):
        return False

    # Check auth_date is not older than 5 minutes
    auth_date = int(data.get("auth_date", "0"))
    return time.time() - auth_date <= 300


def create_access_token(telegram_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRE_HOURS)
    payload = {"sub": str(telegram_id), "exp": expire}
    encoded: str = jwt.encode(payload, settings.admin_jwt_secret, algorithm=ALGORITHM)
    return encoded


def decode_access_token(token: str) -> int | None:
    """Decode JWT and return telegram_id, or None if invalid."""
    try:
        payload = jwt.decode(token, settings.admin_jwt_secret, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        if sub is None:
            return None
        return int(sub)
    except (JWTError, ValueError):
        return None
