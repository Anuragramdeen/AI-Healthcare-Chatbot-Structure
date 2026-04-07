"""History routes for symptom, prescription, and profile events."""

import json
from collections import defaultdict

from flask import Blueprint

from models.database import get_connection
from utils.helpers import get_current_user_id, json_success, login_required


history_bp = Blueprint("history", __name__)


def _safe_json_loads(value):
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return {}


def _build_history_from_symptom_rows(rows):
    entries = []
    for row in rows:
        payload = _safe_json_loads(row["result"])
        if row["entry_type"] == "profile":
            entries.append(
                {
                    "id": f"profile-{row['id']}",
                    "type": "profile",
                    "title": payload.get("title", "Profile updated"),
                    "summary": payload.get("summary", "Profile information was updated."),
                    "detail": payload.get("detail", "Your latest profile changes were stored in the backend."),
                    "timestamp": row["date"],
                }
            )
            continue

        entries.append(
            {
                "id": f"symptom-{row['id']}",
                "type": "symptom",
                "title": "Symptom check completed",
                "summary": row["symptoms"],
                "detail": payload.get("description", "A structured symptom response was generated."),
                "timestamp": row["date"],
            }
        )
    return entries


def _build_history_from_prescriptions(rows):
    grouped_rows = defaultdict(list)
    for row in rows:
        grouped_rows[row["batch_id"]].append(row)

    entries = []
    for batch_id, batch_rows in grouped_rows.items():
        parsed_items = [_safe_json_loads(row["details"]) for row in batch_rows]
        medicine_names = [item.get("medicine_name", row["medicine_name"]) for item, row in zip(parsed_items, batch_rows)]
        entries.append(
            {
                "id": f"prescription-{batch_id}",
                "type": "prescription",
                "title": "Prescription analyzed",
                "summary": f"Reviewed {len(batch_rows)} prescription item{'s' if len(batch_rows) != 1 else ''}.",
                "detail": ", ".join(medicine_names),
                "timestamp": batch_rows[0]["created_at"],
            }
        )
    return entries


@history_bp.get("/history")
@login_required
def get_history():
    """Return a combined history feed for the logged-in user."""
    user_id = get_current_user_id()

    connection = get_connection()
    try:
        history_rows = connection.execute(
            """
            SELECT id, symptoms, result, date, entry_type
            FROM history
            WHERE user_id = ?
            ORDER BY date DESC
            """,
            (user_id,),
        ).fetchall()

        prescription_rows = connection.execute(
            """
            SELECT id, medicine_name, details, batch_id, created_at
            FROM prescriptions
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()
    finally:
        connection.close()

    combined_history = _build_history_from_symptom_rows(history_rows)
    combined_history.extend(_build_history_from_prescriptions(prescription_rows))
    combined_history.sort(key=lambda item: item["timestamp"], reverse=True)

    return json_success({"history": combined_history})
