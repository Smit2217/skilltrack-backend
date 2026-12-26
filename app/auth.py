from dataclasses import dataclass
import secrets
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import Faculty, Student

DEMO_STUDENT_EMAILS = frozenset({
    "demo.student@skilltrack.ai",
    "ananya.demo@skilltrack.ai",
    "karan.demo@skilltrack.ai",
})
DEMO_FACULTY_EMAIL = "mentor@skilltrack.ai"

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
oauth2_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


@dataclass(frozen=True)
class FacultyScope:
    is_demo: bool


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def create_access_token(user_id: int, role: str = "student") -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": str(user_id), "role": role, "exp": expires}, settings.secret_key, algorithm="HS256")


def get_current_student(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Student:
    error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        if payload.get("role", "student") != "student":
            raise error
        student_id = int(payload.get("sub", ""))
    except (JWTError, ValueError, TypeError):
        raise error
    student = db.get(Student, student_id)
    if not student:
        raise error
    return student


def get_current_faculty(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Faculty:
    error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired faculty token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        if payload.get("role") != "faculty":
            raise error
        faculty_id = int(payload.get("sub", ""))
    except (JWTError, ValueError, TypeError):
        raise error
    member = db.get(Faculty, faculty_id)
    if not member:
        raise error
    return member


def require_faculty(x_faculty_key: str | None = Header(default=None)) -> None:
    """Allow faculty admin routes only with the shared key. Closed if no key is configured."""
    expected = settings.faculty_api_key
    if not expected or not x_faculty_key or not secrets.compare_digest(x_faculty_key.encode(), expected.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Faculty access required")


def require_faculty_or_key(
    token: str | None = Depends(oauth2_optional),
    x_faculty_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> FacultyScope:
    """Allow faculty routes with either a signed faculty JWT or the shared X-Faculty-Key.

    The seeded demo faculty account receives `FacultyScope(is_demo=True)` and must only
    ever see seeded demo students.
    """
    expected = settings.faculty_api_key
    if expected and x_faculty_key and secrets.compare_digest(x_faculty_key.encode(), expected.encode()):
        return FacultyScope(is_demo=False)
    if token:
        try:
            payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
            if payload.get("role") == "faculty":
                faculty_id = int(payload.get("sub", ""))
                member = db.get(Faculty, faculty_id)
                if member:
                    return FacultyScope(is_demo=member.email.strip().lower() == DEMO_FACULTY_EMAIL)
        except (JWTError, ValueError, TypeError):
            pass
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Faculty sign-in required")
