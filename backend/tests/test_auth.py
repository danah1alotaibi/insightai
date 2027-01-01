import uuid
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import select, text

from app.models import Dataset, User

PASSWORD = "Str0ngPassw0rd"


def register(client, email="sara@example.com", password=PASSWORD):
    body = {"email": email, "full_name": "Test User", "password": password}
    return client.post("/api/v1/auth/register", json=body)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}


def test_register_returns_token_and_hashes_password(client, db):
    response = register(client)
    assert response.status_code == 201
    assert "password_hash" not in response.json()["user"]
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    stored = db.scalar(select(User)).password_hash
    assert stored.startswith("$argon2id$") and PASSWORD not in stored


def test_duplicate_email_is_case_insensitive(client):
    register(client)
    assert register(client, email="SARA@example.com").status_code == 409


def test_weak_password_is_rejected_without_echoing_it(client):
    response = register(client, password="onlyletters")
    assert response.status_code == 422
    assert "onlyletters" not in response.text


def test_login_failures_look_identical(client):
    register(client)
    wrong = client.post(
        "/api/v1/auth/login", json={"email": "sara@example.com", "password": "nope12345"}
    )
    unknown = client.post(
        "/api/v1/auth/login", json={"email": "who@example.com", "password": "nope12345"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_is_rate_limited(client):
    body = {"email": "who@example.com", "password": "nope12345"}
    codes = [client.post("/api/v1/auth/login", json=body).status_code for _ in range(11)]
    assert codes[-1] == 429


def test_protected_route_rejects_missing_forged_and_expired_tokens(client):
    user_id = register(client).json()["user"]["id"]
    now = datetime.now(UTC)
    claims = {"sub": user_id, "ver": 0, "exp": now + timedelta(minutes=5)}
    forged = jwt.encode(claims, "a-different-secret-of-enough-length-000", algorithm="HS256")
    expired = jwt.encode(
        {**claims, "exp": now - timedelta(minutes=1)},
        "test-only-secret-that-is-long-enough-123456",
        algorithm="HS256",
    )
    assert client.get("/api/v1/users/me").status_code == 401
    for token in (forged, expired, "garbage"):
        assert client.get("/api/v1/users/me", headers=bearer(token)).status_code == 401


def test_refresh_rotates_and_late_reuse_ends_all_sessions(client, db):
    register(client)
    old = client.cookies.get("refresh_token")
    first = client.post("/api/v1/auth/refresh")
    assert first.status_code == 200
    assert client.cookies.get("refresh_token") != old

    new_cookie = client.cookies.get("refresh_token")
    client.cookies.clear()
    db.execute(text("UPDATE refresh_tokens SET revoked_at = revoked_at - interval '1 minute'"))
    db.commit()
    stolen = client.post("/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={old}"})
    assert stolen.status_code == 401
    after = client.post("/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={new_cookie}"})
    assert after.status_code == 401
    token = first.json()["access_token"]
    assert client.get("/api/v1/users/me", headers=bearer(token)).status_code == 401


def test_quick_double_reload_keeps_the_session(client):
    register(client)
    old = {"Cookie": f"refresh_token={client.cookies.get('refresh_token')}"}
    client.cookies.clear()
    assert client.post("/api/v1/auth/refresh", headers=old).status_code == 200
    client.cookies.clear()
    assert client.post("/api/v1/auth/refresh", headers=old).status_code == 200


def test_logout_revokes_refresh_token(client):
    register(client)
    raw = client.cookies.get("refresh_token")
    assert client.post("/api/v1/auth/logout").status_code == 204
    replay = client.post("/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={raw}"})
    assert replay.status_code == 401


def test_profile_update_and_password_change(client):
    old_token = register(client).json()["access_token"]
    updated = client.patch(
        "/api/v1/users/me", json={"full_name": "New Name"}, headers=bearer(old_token)
    )
    assert updated.json()["full_name"] == "New Name"

    changed = client.post(
        "/api/v1/users/me/password",
        json={"current_password": PASSWORD, "new_password": "An0therPassw0rd"},
        headers=bearer(old_token),
    )
    assert changed.status_code == 200
    assert client.get("/api/v1/users/me", headers=bearer(old_token)).status_code == 401
    new_token = changed.json()["access_token"]
    assert client.get("/api/v1/users/me", headers=bearer(new_token)).status_code == 200


def test_users_cannot_see_each_others_datasets(client, db):
    alice = register(client, "alice@example.com").json()
    bob = register(client, "bob@example.com").json()
    dataset = Dataset(owner_id=uuid.UUID(alice["user"]["id"]), name="Alice sales", row_count=3)
    db.add(dataset)
    db.commit()

    url = f"/api/v1/datasets/{dataset.id}"
    assert client.get(url, headers=bearer(alice["access_token"])).status_code == 200
    assert client.get(url, headers=bearer(bob["access_token"])).status_code == 404
    assert client.get("/api/v1/datasets", headers=bearer(bob["access_token"])).json() == []
