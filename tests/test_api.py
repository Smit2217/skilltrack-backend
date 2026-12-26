import os
os.environ["DATABASE_URL"] = "sqlite:///./test_skilltrack.db"
os.environ["SECRET_KEY"] = "test-secret"

from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine, SessionLocal
from app.models import Career, CareerSkill, Skill

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    python = Skill(name="Python", category="Technical")
    db.add(python); db.flush()
    career = Career(name="AI/ML Engineer", description="Test career")
    db.add(career); db.flush()
    db.add(CareerSkill(career_id=career.id, skill_id=python.id, required_score=80, importance=1))
    db.commit()

client = TestClient(app)


def test_register_login_and_gap():
    response = client.post("/api/auth/register", json={"name":"Test Student", "email":"test@example.com", "password":"secret123"})
    assert response.status_code == 201
    token = client.post("/api/auth/login", json={"email":"test@example.com", "password":"secret123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    career_id = client.get("/api/careers").json()[0]["id"]
    assert client.put("/api/student/career-goal", headers=headers, json={"career_id": career_id}).status_code == 200
    skill_id = client.get("/api/skills").json()[0]["id"]
    assert client.put("/api/student/skills", headers=headers, json={"skill_id":skill_id,"current_score":45,"confidence_score":40}).status_code == 200
    gaps = client.get("/api/student/skill-gaps", headers=headers).json()
    assert gaps[0]["gap"] == 35
    assert gaps[0]["priority"] == "high"


def test_faculty_routes_require_key(monkeypatch):
    from app.config import settings
    client = TestClient(app)
    monkeypatch.setattr(settings, "faculty_api_key", "test-key")
    assert client.get("/api/faculty/students").status_code == 403
    assert client.get("/api/faculty/students", headers={"X-Faculty-Key": "wrong"}).status_code == 403
    assert client.get("/api/faculty/students", headers={"X-Faculty-Key": "test-key"}).status_code == 200


def test_security_headers_and_email_normalization():
    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "DENY"
    assert health.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    r1 = client.post("/api/auth/register", json={"name": "Case User", "email": "Case@Example.com", "password": "secret123"})
    assert r1.status_code == 201
    assert r1.json()["email"] == "case@example.com"
    r2 = client.post("/api/auth/register", json={"name": "Dup User", "email": "case@example.com", "password": "secret123"})
    assert r2.status_code == 409
    login_ok = client.post("/api/auth/login", json={"email": "CASE@example.com", "password": "secret123"})
    assert login_ok.status_code == 200


def test_project_and_certification_idor_protection():
    client.post("/api/auth/register", json={"name": "Owner", "email": "owner@example.com", "password": "secret123"})
    client.post("/api/auth/register", json={"name": "Other", "email": "other@example.com", "password": "secret123"})
    owner_token = client.post("/api/auth/login", json={"email": "owner@example.com", "password": "secret123"}).json()["access_token"]
    other_token = client.post("/api/auth/login", json={"email": "other@example.com", "password": "secret123"}).json()["access_token"]
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    proj = client.post("/api/student/projects", headers=owner_headers, json={"title": "Demo App", "technologies": "React, FastAPI"})
    assert proj.status_code == 201
    proj_id = proj.json()["id"]
    assert client.delete(f"/api/student/projects/{proj_id}", headers=other_headers).status_code == 404
    assert client.delete(f"/api/student/projects/{proj_id}", headers=owner_headers).status_code == 204


def test_demo_faculty_only_sees_demo_students_on_every_route(monkeypatch):
    from datetime import date, timedelta
    from app.auth import DEMO_FACULTY_EMAIL, hash_password
    from app.config import settings
    from app.models import Faculty, SkillProgress, Student

    monkeypatch.setattr(settings, "faculty_api_key", "admin-test-key")
    admin_headers = {"X-Faculty-Key": "admin-test-key"}

    with SessionLocal() as db:
        skill = db.query(Skill).first()
        career = db.query(Career).first()
        demo_student = Student(
            name="Demo Aarav",
            email="demo.student@skilltrack.ai",
            password_hash=hash_password("demo-pass-123"),
            career_goal=career.name,
        )
        real_student = Student(
            name="Real Private Student",
            email="private.real@example.com",
            password_hash=hash_password("real-pass-123"),
            career_goal=career.name,
        )
        faculty = Faculty(
            name="Dr. Meera Nair",
            email=DEMO_FACULTY_EMAIL,
            password_hash=hash_password("faculty-pass-123"),
            department="CS",
        )
        db.add_all([demo_student, real_student, faculty])
        db.flush()
        # Give BOTH students stagnant progress so /low-progress would leak the real one if unscoped.
        today = date.today()
        for stu in (demo_student, real_student):
            db.add(SkillProgress(student_id=stu.id, skill_id=skill.id, score=60, date=today - timedelta(days=5)))
            db.add(SkillProgress(student_id=stu.id, skill_id=skill.id, score=55, date=today))
        db.commit()
        demo_id, real_id = demo_student.id, real_student.id

    demo_token = client.post("/api/auth/demo-faculty").json()["access_token"]
    demo_headers = {"Authorization": f"Bearer {demo_token}"}

    # List endpoints: only demo students appear for demo faculty
    demo_list = client.get("/api/faculty/students", headers=demo_headers)
    assert demo_list.status_code == 200
    demo_emails = {s["email"] for s in demo_list.json()}
    assert "demo.student@skilltrack.ai" in demo_emails
    assert "private.real@example.com" not in demo_emails

    demo_low = client.get("/api/faculty/students/low-progress", headers=demo_headers)
    assert demo_low.status_code == 200
    low_emails = {s["email"] for s in demo_low.json()}
    assert "demo.student@skilltrack.ai" in low_emails
    assert "private.real@example.com" not in low_emails

    # Per-student endpoints: demo student allowed, real student returns 404
    for suffix in ("skills", "progress", "skill-gaps"):
        assert client.get(f"/api/faculty/students/{demo_id}/{suffix}", headers=demo_headers).status_code == 200
        assert client.get(f"/api/faculty/students/{real_id}/{suffix}", headers=demo_headers).status_code == 404

    # Admin key still sees real student across every route
    admin_list = client.get("/api/faculty/students", headers=admin_headers)
    assert admin_list.status_code == 200
    assert "private.real@example.com" in {s["email"] for s in admin_list.json()}
    for suffix in ("skills", "progress", "skill-gaps"):
        assert client.get(f"/api/faculty/students/{real_id}/{suffix}", headers=admin_headers).status_code == 200
