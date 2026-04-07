"""Session and bearer-token helpers used by the authentication routes."""

from itsdangerous import BadSignature, BadTimeSignature, URLSafeTimedSerializer
from flask import current_app, session


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="healthchat-auth")


def store_user_session(user_id: int) -> None:
    session.clear()
    session["user_id"] = user_id


def clear_user_session() -> None:
    session.clear()


def create_auth_token(user_id: int) -> str:
    return _serializer().dumps({"user_id": user_id})


def read_user_id_from_token(token: str, max_age: int = 60 * 60 * 24 * 7):
    if not token:
        return None

    try:
        payload = _serializer().loads(token, max_age=max_age)
    except (BadSignature, BadTimeSignature):
        return None

    return payload.get("user_id")
