from __future__ import annotations

from app import db


def _register(client, email: str = "fan@example.com", name: str = "Race Fan"):
    return client.post(
        "/api/auth/register",
        json={
            "email": email,
            "display_name": name,
            "password": "strategy2027",
        },
    )


def test_register_me_logout_flow(client):
    created = _register(client)
    assert created.status_code == 201
    payload = created.json()
    assert payload["user"]["email"] == "fan@example.com"
    assert payload["user"]["role"] == "user"
    assert payload["csrf_token"]
    assert "lapline_session=" in created.headers["set-cookie"]
    assert "HttpOnly" in created.headers["set-cookie"]

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["display_name"] == "Race Fan"

    rejected = client.post("/api/auth/logout")
    assert rejected.status_code == 403

    logged_out = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": payload["csrf_token"]},
    )
    assert logged_out.status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_duplicate_email_and_password_validation(client):
    assert _register(client).status_code == 201
    assert _register(client).status_code == 409
    weak = client.post(
        "/api/auth/register",
        json={
            "email": "other@example.com",
            "display_name": "Other Fan",
            "password": "allletters",
        },
    )
    assert weak.status_code == 422


def test_saved_workspace_is_owned_and_durable(client):
    auth = _register(client).json()
    headers = {"X-CSRF-Token": auth["csrf_token"]}
    saved = client.post(
        "/api/workspaces",
        headers=headers,
        json={
            "name": "Bahrain race call",
            "route": "/live",
            "year": 2025,
            "event": "Bahrain Grand Prix",
            "session_code": "R",
            "state": {"driver": 4, "pit_in_laps": 2},
        },
    )
    assert saved.status_code == 201
    item = saved.json()
    assert item["state"]["pit_in_laps"] == 2

    listed = client.get("/api/workspaces")
    assert listed.status_code == 200
    assert listed.json()[0]["name"] == "Bahrain race call"

    assert client.delete(
        f"/api/workspaces/{item['id']}", headers=headers
    ).status_code == 204
    assert client.get("/api/workspaces").json() == []


def test_admin_role_is_enforced(client):
    first = _register(client, "admin@example.com", "Admin Candidate").json()
    denied = client.get("/api/admin/overview")
    assert denied.status_code == 403

    db.admin_update_user(first["user"]["id"], role="admin")
    overview = client.get("/api/admin/overview")
    assert overview.status_code == 200
    assert overview.json()["users"] == 1
    assert overview.json()["admins"] == 1

    second_client = client
    # Admin writes still require the per-session CSRF value.
    rejected = second_client.patch(
        f"/api/admin/users/{first['user']['id']}",
        json={"disabled": True},
    )
    assert rejected.status_code == 403
    self_disable = second_client.patch(
        f"/api/admin/users/{first['user']['id']}",
        headers={"X-CSRF-Token": first["csrf_token"]},
        json={"disabled": True},
    )
    assert self_disable.status_code == 409
