"""Authentication and profile routes."""

import json

from flask import Blueprint

from models.database import get_connection
from utils.disclaimer import get_disclaimer
from utils.hash import hash_password, verify_password
from utils.helpers import (
    PROFILE_DEFAULTS,
    fetch_user_with_profile,
    get_current_user_id,
    get_request_data,
    is_valid_email,
    iso_now,
    json_error,
    json_success,
    login_required,
    normalize_email,
)
from utils.token_manager import clear_user_session, create_auth_token, store_user_session


auth_bp = Blueprint("auth", __name__)


def _fetch_user_by_email(connection, email):
    return connection.execute(
        "SELECT id, name, email, password FROM users WHERE email = ?",
        (normalize_email(email),),
    ).fetchone()


def _fetch_profile_by_user_id(connection, user_id):
    return connection.execute(
        """
        SELECT username, phone, date_of_birth, address, blood_group, allergies,
               current_medications, emergency_contact
        FROM user_profiles
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()


def _upsert_profile(connection, user_id, payload):
    connection.execute(
        """
        INSERT INTO user_profiles (
            user_id, username, phone, date_of_birth, address, blood_group,
            allergies, current_medications, emergency_contact
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            username = excluded.username,
            phone = excluded.phone,
            date_of_birth = excluded.date_of_birth,
            address = excluded.address,
            blood_group = excluded.blood_group,
            allergies = excluded.allergies,
            current_medications = excluded.current_medications,
            emergency_contact = excluded.emergency_contact
        """,
        (
            user_id,
            payload.get("username") or None,
            payload.get("phone", ""),
            payload.get("dateOfBirth", ""),
            payload.get("address", ""),
            payload.get("bloodGroup", ""),
            payload.get("allergies", ""),
            payload.get("currentMedications", ""),
            payload.get("emergencyContact", ""),
        ),
    )


@auth_bp.post("/signup")
def signup():
    """Register a new user and start a session."""
    data = get_request_data()

    name = data.get("name") or data.get("fullName", "")
    email = normalize_email(data.get("email"))
    password = data.get("password", "")
    username = data.get("username", "")

    if not name or not email or not password:
        return json_error("Name, email, and password are required.")
    if not is_valid_email(email):
        return json_error("Please enter a valid email address.")
    if len(password) < 6:
        return json_error("Password must contain at least 6 characters.")
    if username and len(username) < 3:
        return json_error("Username must contain at least 3 characters.")

    connection = get_connection()
    try:
        if _fetch_user_by_email(connection, email):
            return json_error("An account with this email already exists.", status=409)

        if username:
            username_exists = connection.execute(
                "SELECT user_id FROM user_profiles WHERE username = ?",
                (username,),
            ).fetchone()
            if username_exists:
                return json_error("This username is already in use.", status=409)

        cursor = connection.execute(
            "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
            (name, email, hash_password(password)),
        )
        user_id = cursor.lastrowid
        _upsert_profile(connection, user_id, {**PROFILE_DEFAULTS, "username": username})
        connection.commit()
    finally:
        connection.close()

    store_user_session(user_id)
    user = fetch_user_with_profile(user_id)
    return json_success(
        {
            "user": user,
            "auth_token": create_auth_token(user_id),
            "redirect_url": "/index.html",
            "disclaimer": get_disclaimer(),
        },
        message="Signup successful.",
        status=201,
    )


@auth_bp.post("/login")
def login():
    """Authenticate a user with email and password."""
    data = get_request_data()
    email = normalize_email(data.get("email"))
    password = data.get("password", "")

    if not email or not password:
        return json_error("Email and password are required.")

    connection = get_connection()
    try:
        user_row = _fetch_user_by_email(connection, email)
        if not user_row or not verify_password(user_row["password"], password):
            return json_error("Invalid email or password.", status=401)
    finally:
        connection.close()

    store_user_session(user_row["id"])
    user = fetch_user_with_profile(user_row["id"])
    return json_success(
        {"user": user, "auth_token": create_auth_token(user_row["id"]), "redirect_url": "/index.html"},
        message="Login successful.",
    )


@auth_bp.get("/session")
def session_status():
    """Return the active session if a user is logged in."""
    user_id = get_current_user_id()
    if not user_id:
        return json_error("No active session.", status=401)

    user = fetch_user_with_profile(user_id)
    if not user:
        clear_user_session()
        return json_error("Session is no longer valid.", status=401)

    return json_success({"authenticated": True, "user": user})


@auth_bp.get("/profile")
@login_required
def get_profile():
    """Return the logged-in user's profile."""
    user = fetch_user_with_profile(get_current_user_id())
    if not user:
        clear_user_session()
        return json_error("Profile not found.", status=404)
    return json_success({"user": user})


@auth_bp.put("/profile")
@login_required
def update_profile():
    """Update the logged-in user's profile fields."""
    user_id = get_current_user_id()
    data = get_request_data()

    updated_name = data.get("fullName") or data.get("name", "")
    updated_email = normalize_email(data.get("email"))
    username = data.get("username", "")

    if not updated_name or not updated_email:
        return json_error("Full name and email are required.")
    if not is_valid_email(updated_email):
        return json_error("Please enter a valid email address.")
    if username and len(username) < 3:
        return json_error("Username must contain at least 3 characters.")

    connection = get_connection()
    try:
        current_user = connection.execute(
            "SELECT id, name, email FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not current_user:
            clear_user_session()
            return json_error("User account not found.", status=404)

        email_owner = _fetch_user_by_email(connection, updated_email)
        if email_owner and email_owner["id"] != user_id:
            return json_error("Another account already uses this email.", status=409)

        if username:
            username_owner = connection.execute(
                "SELECT user_id FROM user_profiles WHERE username = ?",
                (username,),
            ).fetchone()
            if username_owner and username_owner["user_id"] != user_id:
                return json_error("This username is already in use.", status=409)

        current_profile = _fetch_profile_by_user_id(connection, user_id)
        current_profile = dict(current_profile) if current_profile else {}

        normalized_payload = {
            "username": username,
            "phone": data.get("phone", ""),
            "dateOfBirth": data.get("dateOfBirth", ""),
            "address": data.get("address", ""),
            "bloodGroup": data.get("bloodGroup", ""),
            "allergies": data.get("allergies", ""),
            "currentMedications": data.get("currentMedications", ""),
            "emergencyContact": data.get("emergencyContact", ""),
        }

        changed_fields = []
        if current_user["name"] != updated_name:
            changed_fields.append("full name")
        if current_user["email"] != updated_email:
            changed_fields.append("email")

        profile_field_map = {
            "username": "username",
            "phone": "phone",
            "dateOfBirth": "date_of_birth",
            "address": "address",
            "bloodGroup": "blood_group",
            "allergies": "allergies",
            "currentMedications": "current_medications",
            "emergencyContact": "emergency_contact",
        }

        for api_field, database_field in profile_field_map.items():
            if str(current_profile.get(database_field, "")) != str(normalized_payload.get(api_field, "")):
                changed_fields.append(api_field)

        connection.execute(
            "UPDATE users SET name = ?, email = ? WHERE id = ?",
            (updated_name, updated_email, user_id),
        )
        _upsert_profile(connection, user_id, normalized_payload)

        if changed_fields:
            history_payload = {
                "title": "Profile updated",
                "summary": f"Updated {', '.join(changed_fields)}.",
                "detail": "Profile information was saved to the backend.",
            }
            connection.execute(
                """
                INSERT INTO history (user_id, symptoms, result, date, entry_type)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    "Profile update",
                    json.dumps(history_payload),
                    iso_now(),
                    "profile",
                ),
            )

        connection.commit()
    finally:
        connection.close()

    user = fetch_user_with_profile(user_id)
    return json_success({"user": user}, message="Profile updated successfully.")


@auth_bp.get("/logout")
def logout():
    """Clear the current session."""
    clear_user_session()
    return json_success(
        {"redirect_url": "/login.html"},
        message="Logged out successfully.",
    )
