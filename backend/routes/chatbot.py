"""Symptom chatbot routes backed by the Groq API."""

import json

from flask import Blueprint, jsonify

from models.database import get_connection
from utils.disclaimer import append_disclaimer
from utils.groq_medical_api import (
    ExternalMedicalApiError,
    analyze_symptoms,
    build_error_payload,
    build_success_payload,
)
from utils.helpers import get_current_user_id, get_request_data, iso_now, login_required


chatbot_bp = Blueprint("chatbot", __name__)

@chatbot_bp.post("/predict")
@login_required
def predict():
    """Process symptom input and return a Groq-backed structured response."""
    data = get_request_data()
    symptoms = data.get("symptoms") or data.get("message", "")

    if not symptoms:
        return jsonify(build_error_payload("Symptom text is required.")), 400

    try:
        response_payload = append_disclaimer(analyze_symptoms(symptoms))
    except ExternalMedicalApiError as error:
        return jsonify(build_error_payload(error.message)), error.status_code

    user_id = get_current_user_id()

    connection = get_connection()
    try:
        connection.execute(
            """
            INSERT INTO history (user_id, symptoms, result, date, entry_type)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user_id,
                symptoms,
                json.dumps(response_payload),
                iso_now(),
                "symptom",
            ),
        )
        connection.commit()
    finally:
        connection.close()

    return jsonify(build_success_payload(response_payload, legacy_key="response")), 200
