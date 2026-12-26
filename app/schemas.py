from datetime import date as date_type, datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    college: str | None = Field(default=None, max_length=180)
    branch: str | None = Field(default=None, max_length=120)
    year: int | None = Field(default=None, ge=1, le=10)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class StudentProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    college: str | None = Field(default=None, max_length=180)
    branch: str | None = Field(default=None, max_length=120)
    year: int | None = Field(default=None, ge=1, le=10)


class StudentOut(ORMModel):
    id: int
    name: str
    email: EmailStr
    college: str | None
    branch: str | None
    year: int | None
    career_goal: str | None


class SkillCreate(BaseModel):
    skill_id: int
    current_score: float = Field(ge=0, le=100)
    confidence_score: float = Field(default=0, ge=0, le=100)


class SkillOut(ORMModel):
    id: int
    skill_id: int
    current_score: float
    confidence_score: float
    last_updated: datetime
    skill_name: str | None = None
    category: str | None = None


class SkillCatalogOut(ORMModel):
    id: int
    name: str
    category: str
    description: str | None


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    technologies: str | None = Field(default=None, max_length=500)
    date: date_type | None = None
    status: str = Field(default="in_progress", max_length=50)


class ProjectOut(ORMModel):
    id: int
    student_id: int
    title: str
    description: str | None
    technologies: str | None
    date: date_type | None
    status: str


class CertificationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    issuing_organization: str | None = Field(default=None, max_length=180)
    date: date_type | None = None
    verification_status: str = Field(default="pending", max_length=50)


class CertificationOut(ORMModel):
    id: int
    student_id: int
    name: str
    issuing_organization: str | None
    date: date_type | None
    verification_status: str


class CareerOut(ORMModel):
    id: int
    name: str
    description: str | None


class CareerSkillOut(BaseModel):
    skill_id: int
    skill_name: str
    required_score: float
    importance: float


class CareerGoalRequest(BaseModel):
    career_id: int


class AssessmentCreate(BaseModel):
    skill_id: int
    score: float = Field(ge=0, le=100)
    date: date_type | None = None


class AssessmentOut(ORMModel):
    id: int
    student_id: int
    skill_id: int
    score: float
    date: date_type


class GapOut(BaseModel):
    skill_id: int
    skill_name: str
    current_score: float
    required_score: float
    gap: float
    importance: float
    priority: str
    status: str


class RoadmapStep(BaseModel):
    skill_name: str
    priority: str
    steps: list[str]


class FacultyOut(ORMModel):
    id: int
    name: str
    email: EmailStr
    department: str | None


class FacultyRegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    department: str | None = Field(default=None, max_length=120)


class FacultyTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    faculty: FacultyOut


class DemoStudentLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    student: StudentOut


class ProgressOut(BaseModel):
    skill_id: int
    skill_name: str
    latest_score: float
    previous_score: float | None
    change: float | None
    last_updated: date_type | None
    stagnant: bool
