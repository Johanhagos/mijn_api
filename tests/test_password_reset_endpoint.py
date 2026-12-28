import importlib
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def password_reset_app(monkeypatch, tmp_path):
    monkeypatch.delenv("RAILWAY_ENVIRONMENT", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")

    import main

    main = importlib.reload(main)
    main._password_reset_attempts.clear()
    main.save_users([{
        "id": 1,
        "name": "merchant@example.com",
        "email": "merchant@example.com",
        "password": main._hash_password("old-password"),
        "role": "merchant",
    }])
    monkeypatch.setattr(main, "IS_PROD", True)

    return main, TestClient(main.app)


def _token_from_email(body):
    reset_link = re.search(r"https://\S+/reset-password\?token=\S+", body)
    assert reset_link
    return parse_qs(urlparse(reset_link.group(0)).query)["token"][0]


def test_reset_request_sends_single_use_token_and_resets_password(
    password_reset_app, monkeypatch
):
    main, client = password_reset_app
    sent_emails = []
    monkeypatch.setattr(
        main,
        "_send_email_smtp",
        lambda recipient, subject, body: sent_emails.append(
            (recipient, subject, body)
        ) or True,
    )

    response = client.post(
        "/forgot_password", json={"email": "merchant@example.com"}
    )
    assert response.status_code == 202
    assert len(sent_emails) == 1
    token = _token_from_email(sent_emails[0][2])
    assert token not in str(main.load_users())

    reset = client.post(
        "/reset_password",
        json={"token": token, "new_password": "new-password-123"},
    )
    assert reset.status_code == 200
    assert client.post(
        "/login",
        json={"name": "merchant@example.com", "password": "new-password-123"},
    ).status_code == 200
    assert client.post(
        "/reset_password",
        json={"token": token, "new_password": "another-password"},
    ).status_code == 400


def test_reset_request_does_not_disclose_unknown_accounts(
    password_reset_app, monkeypatch
):
    main, client = password_reset_app
    sent_emails = []
    monkeypatch.setattr(
        main,
        "_send_email_smtp",
        lambda *args: sent_emails.append(args) or True,
    )

    known = client.post(
        "/forgot_password", json={"email": "merchant@example.com"}
    )
    unknown = client.post(
        "/forgot_password", json={"email": "nobody@example.com"}
    )

    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert len(sent_emails) == 1


def test_reset_rejects_expired_token(password_reset_app, monkeypatch):
    main, client = password_reset_app
    sent_emails = []
    monkeypatch.setattr(
        main,
        "_send_email_smtp",
        lambda recipient, subject, body: sent_emails.append(body) or True,
    )
    request = client.post(
        "/forgot_password", json={"email": "merchant@example.com"}
    )
    token = _token_from_email(sent_emails[0])

    users = main.load_users()
    users[0]["password_reset_expires_at"] = (
        datetime.now(timezone.utc) - timedelta(minutes=1)
    ).isoformat()
    main.save_users(users)

    response = client.post(
        "/reset_password",
        json={"token": token, "new_password": "new-password-123"},
    )
    assert request.status_code == 202
    assert response.status_code == 400


def test_reset_request_reports_missing_smtp_configuration(
    password_reset_app, monkeypatch
):
    _, client = password_reset_app
    monkeypatch.delenv("SMTP_HOST")

    response = client.post(
        "/forgot_password", json={"email": "merchant@example.com"}
    )

    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["detail"]
