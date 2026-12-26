from datetime import date, timedelta
import secrets
from sqlalchemy import select

from app.auth import hash_password
from app.database import Base, SessionLocal, engine, ensure_schema_updates
from app.models import (
    Assessment,
    Career,
    CareerSkill,
    Certification,
    Faculty,
    Project,
    Skill,
    SkillProgress,
    Student,
    StudentSkill,
)

Base.metadata.create_all(bind=engine)
ensure_schema_updates()

SKILLS = [
    ("Python", "Technical", "Programming with Python."),
    ("Machine Learning", "Technical", "Core supervised and unsupervised learning concepts."),
    ("Statistics", "Technical", "Probability, inference, and descriptive statistics."),
    ("SQL", "Technical", "Querying and modeling relational data."),
    ("Communication", "Soft Skill", "Clear written, verbal, and presentation communication."),
    ("Git", "Technical", "Version control and collaborative development."),
    ("Cloud Computing", "Technical", "Cloud infrastructure and deployment fundamentals."),
    ("Cybersecurity", "Technical", "Security principles, threats, and defensive practices."),
]
CAREERS = {
    "Software Developer": [("Python", 70, 1.0), ("SQL", 60, 0.8), ("Git", 65, 0.8), ("Communication", 60, 0.6)],
    "AI/ML Engineer": [("Python", 80, 1.0), ("Machine Learning", 80, 1.0), ("Statistics", 70, 0.9), ("SQL", 60, 0.6)],
    "Data Scientist": [("Python", 75, 1.0), ("Machine Learning", 70, 0.9), ("Statistics", 80, 1.0), ("SQL", 75, 0.9)],
    "Cybersecurity Analyst": [("Cybersecurity", 80, 1.0), ("Python", 60, 0.6), ("Communication", 65, 0.7)],
    "Cloud Engineer": [("Cloud Computing", 80, 1.0), ("Python", 65, 0.7), ("Git", 65, 0.6), ("Cybersecurity", 60, 0.7)],
}


def ensure_student_demo(
    db,
    skills: dict[str, Skill],
    *,
    name: str,
    email: str,
    college: str,
    branch: str,
    year: int,
    career_goal: str,
    skill_scores: list[tuple[str, float, float]],
    assessments: list[tuple[str, float, int]],
    projects: list[tuple[str, str, str, str]],
    certs: list[tuple[str, str, str]],
) -> None:
    student = db.scalar(select(Student).where(Student.email == email))
    if student:
        return
    student = Student(
        name=name,
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        college=college,
        branch=branch,
        year=year,
        career_goal=career_goal,
    )
    db.add(student)
    db.flush()

    for skill_name, current_score, confidence_score in skill_scores:
        skill = skills[skill_name]
        db.add(
            StudentSkill(
                student_id=student.id,
                skill_id=skill.id,
                current_score=current_score,
                confidence_score=confidence_score,
            )
        )

    today = date.today()
    for skill_name, score, days_ago in assessments:
        skill = skills[skill_name]
        d = today - timedelta(days=days_ago)
        db.add(Assessment(student_id=student.id, skill_id=skill.id, score=score, date=d))
        db.add(SkillProgress(student_id=student.id, skill_id=skill.id, score=score, date=d))

    for title, description, technologies, status in projects:
        db.add(
            Project(
                student_id=student.id,
                title=title,
                description=description,
                technologies=technologies,
                date=today - timedelta(days=7),
                status=status,
            )
        )

    for cert_name, issuer, verification_status in certs:
        db.add(
            Certification(
                student_id=student.id,
                name=cert_name,
                issuing_organization=issuer,
                date=today - timedelta(days=20),
                verification_status=verification_status,
            )
        )


with SessionLocal() as db:
    skills = {}
    for name, category, description in SKILLS:
        skill = db.scalar(select(Skill).where(Skill.name == name)) or Skill(name=name, category=category, description=description)
        db.add(skill)
        db.flush()
        skills[name] = skill

    for name, requirements in CAREERS.items():
        career = db.scalar(select(Career).where(Career.name == name)) or Career(name=name, description=f"Skills and learning path for {name}.")
        db.add(career)
        db.flush()
        existing = {link.skill_id for link in career.skills}
        for skill_name, required_score, importance in requirements:
            if skills[skill_name].id not in existing:
                db.add(CareerSkill(career_id=career.id, skill_id=skills[skill_name].id, required_score=required_score, importance=importance))

    ensure_student_demo(
        db,
        skills,
        name="Aarav Sharma",
        email="demo.student@skilltrack.ai",
        college="National Institute of Technology",
        branch="Computer Science & AI",
        year=3,
        career_goal="AI/ML Engineer",
        skill_scores=[
            ("Python", 84, 86),
            ("Machine Learning", 58, 54),
            ("Statistics", 46, 48),
            ("SQL", 72, 70),
            ("Git", 79, 80),
            ("Communication", 68, 72),
        ],
        assessments=[
            ("Python", 74, 30),
            ("Python", 84, 5),
            ("Machine Learning", 50, 25),
            ("Machine Learning", 58, 4),
            ("Statistics", 42, 20),
            ("Statistics", 46, 2),
        ],
        projects=[
            (
                "Face Recognition Attendance",
                "Real-time classroom attendance tracker with anti-spoofing checks and CSV export.",
                "Python, OpenCV, FastAPI",
                "completed",
            ),
            (
                "SkillTrack Analytics API",
                "REST API powering skill gap calculation, JWT auth, and mentor progress insights.",
                "FastAPI, SQLAlchemy, PostgreSQL",
                "completed",
            ),
            (
                "Campus Study Assistant",
                "Prototype Q&A interface over course syllabi and lab notes.",
                "React, TypeScript, Vite",
                "in_progress",
            ),
        ],
        certs=[
            ("DeepLearning.AI ML Specialization", "Coursera", "verified"),
            ("Google Cloud Associate", "Google Cloud", "pending"),
        ],
    )

    ensure_student_demo(
        db,
        skills,
        name="Ananya Desai",
        email="ananya.demo@skilltrack.ai",
        college="National Institute of Technology",
        branch="Data Science",
        year=3,
        career_goal="Data Scientist",
        skill_scores=[
            ("Python", 78, 80),
            ("Statistics", 74, 72),
            ("SQL", 82, 85),
            ("Machine Learning", 61, 58),
        ],
        assessments=[
            ("Statistics", 68, 22),
            ("Statistics", 74, 3),
            ("SQL", 82, 6),
        ],
        projects=[
            ("Retail Demand Forecast", "Weekly sales forecasting dashboard with seasonal decomposition.", "Python, Pandas, Prophet", "completed"),
        ],
        certs=[
            ("IBM Data Science Professional", "IBM", "verified"),
        ],
    )

    ensure_student_demo(
        db,
        skills,
        name="Karan Mehta",
        email="karan.demo@skilltrack.ai",
        college="National Institute of Technology",
        branch="Information Technology",
        year=2,
        career_goal="Software Developer",
        skill_scores=[
            ("Python", 52, 48),
            ("SQL", 44, 40),
            ("Git", 60, 62),
            ("Communication", 58, 60),
        ],
        assessments=[
            ("Python", 55, 21),
            ("Python", 52, 3),
            ("SQL", 44, 4),
        ],
        projects=[
            ("Task Tracker CLI", "Lightweight command-line task manager with SQLite storage.", "Python, SQLite", "in_progress"),
        ],
        certs=[],
    )

    demo_faculty = db.scalar(select(Faculty).where(Faculty.email == "mentor@skilltrack.ai"))
    if not demo_faculty:
        db.add(
            Faculty(
                name="Dr. Meera Nair",
                email="mentor@skilltrack.ai",
                password_hash=hash_password(secrets.token_urlsafe(32)),
                department="Computer Science & Engineering",
            )
        )
    elif not demo_faculty.password_hash:
        demo_faculty.password_hash = hash_password(secrets.token_urlsafe(32))

    db.commit()

print("Starter data and demo accounts loaded.")
