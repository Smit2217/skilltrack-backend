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
