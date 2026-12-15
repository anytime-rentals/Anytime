import hashlib
import hmac
import secrets
from uuid import UUID

_RENTAL_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def generate_rental_code() -> str:
    """Generate a non-guessable, human-readable Rental ID (e.g. RNT-7K9P2M4X8Q)."""
    suffix = "".join(secrets.choice(_RENTAL_CODE_ALPHABET) for _ in range(10))
    return f"RNT-{suffix}"


def derive_rental_pass_token(
    *,
    rental_id: UUID,
    rental_code: str,
    pass_nonce: str,
    secret_key: str,
) -> str:
    """Derive a verifiable participant Rental Pass token bound to the Rental ID."""
    mac = hmac.new(
        secret_key.encode(),
        f"{rental_id}:{rental_code}:{pass_nonce}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"RPASS.{rental_code}.{mac[:32]}"


def generate_numeric_otp(length: int = 6) -> str:
    """Generate a cryptographically random numeric OTP of configured length."""
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def hash_otp(
    *,
    rental_id: UUID,
    purpose: str,
    salt: str,
    otp: str,
    secret_key: str,
) -> str:
    """Compute keyed HMAC-SHA256 hash of an OTP before storage."""
    return hmac.new(
        secret_key.encode(),
        f"{rental_id}:{purpose}:{salt}:{otp}".encode(),
        hashlib.sha256,
    ).hexdigest()


def verify_otp_hash(
    *,
    rental_id: UUID,
    purpose: str,
    salt: str,
    candidate_otp: str,
    expected_hash: str,
    secret_key: str,
) -> bool:
    """Verify candidate OTP in constant time."""
    candidate_hash = hash_otp(
        rental_id=rental_id,
        purpose=purpose,
        salt=salt,
        otp=candidate_otp,
        secret_key=secret_key,
    )
    return hmac.compare_digest(candidate_hash, expected_hash)
