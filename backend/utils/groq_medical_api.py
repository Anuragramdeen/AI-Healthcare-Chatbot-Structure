"""Groq-backed helper functions for symptom and prescription analysis."""

import json
import os

import requests
from dotenv import load_dotenv


load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

GROQ_API_URL = os.environ.get("GROQ_API_URL", "https://api.groq.com/openai/v1/chat/completions")
GROQ_MODEL = os.environ.get("GROQ_MEDICAL_MODEL", "llama-3.3-70b-versatile")
GROQ_TIMEOUT_SECONDS = int(os.environ.get("GROQ_API_TIMEOUT", "30"))
NO_DATA_AVAILABLE = "No data available"


class ExternalMedicalApiError(Exception):
    """Raised when the external medical API call fails."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def build_success_payload(data: dict, legacy_key: str | None = None) -> dict:
    payload = {
        "success": True,
        "status": "success",
        "data": data,
    }
    if legacy_key:
        payload[legacy_key] = data
    return payload


def build_error_payload(message: str, data: dict | None = None) -> dict:
    return {
        "success": False,
        "status": "error",
        "error": message,
        "data": data or {"message": message},
    }


def analyze_symptoms(symptoms: str) -> dict:
    parsed_response = _request_json_completion(
        system_prompt=(
            "You are a cautious healthcare information assistant. "
            "Return only valid JSON. Never use markdown. Never claim a confirmed diagnosis. "
            "If the symptoms are too vague, use 'No data available'."
        ),
        user_prompt=(
            "Analyze the symptoms below and return JSON with the exact keys "
            "disease, description, severity, recommended_actions.\n"
            "Rules:\n"
            "- disease must be a short probable condition name or 'No data available'.\n"
            "- description must be one short paragraph under 45 words.\n"
            "- severity must be exactly one of Low, Moderate, High, or No data available.\n"
            "- recommended_actions must be a short array with 2 or 3 items.\n"
            f"Symptoms: {symptoms}"
        ),
        max_completion_tokens=350,
    )

    disease = _clean_text(parsed_response.get("disease")) or NO_DATA_AVAILABLE
    description = _clean_text(parsed_response.get("description")) or NO_DATA_AVAILABLE
    severity = _normalize_severity(parsed_response.get("severity"))
    recommended_actions = _normalize_string_list(
        parsed_response.get("recommended_actions") or parsed_response.get("recommendedActions")
    )

    if disease == NO_DATA_AVAILABLE and description == NO_DATA_AVAILABLE:
        recommended_actions = [NO_DATA_AVAILABLE]

    return {
        "disease": disease,
        "description": description,
        "severity": severity,
        "recommendedActions": recommended_actions or [NO_DATA_AVAILABLE],
        "requiresImmediateAttention": severity == "High",
        "source": "groq-chat-completions",
    }


def analyze_prescription(prescription_text: str) -> list[dict]:
    parsed_response = _request_json_completion(
        system_prompt=(
            "You are a cautious medication information assistant. "
            "Return only valid JSON. Never use markdown. "
            "If a medicine cannot be identified, return an empty items array."
        ),
        user_prompt=(
            "Analyze the prescription text below and return JSON with an items array.\n"
            "Each item must include medicine_name, medicine_use, side_effects, precautions.\n"
            "Rules:\n"
            "- side_effects must be an array of short strings.\n"
            "- precautions must be an array of short strings.\n"
            "- Keep each field concise and medically neutral.\n"
            "- If no medicine name is identifiable, return {\"items\": []}.\n"
            f"Prescription text: {prescription_text}"
        ),
        max_completion_tokens=800,
    )

    raw_items = parsed_response.get("items")
    if not isinstance(raw_items, list):
        raw_items = _wrap_single_prescription_item(parsed_response)

    normalized_items = []
    for raw_item in raw_items[:8]:
        medicine_name = _clean_text(
            raw_item.get("medicine_name") or raw_item.get("medicineName") or raw_item.get("name")
        )
        medicine_use = _clean_text(
            raw_item.get("medicine_use") or raw_item.get("medicineUse") or raw_item.get("use")
        )
        side_effects = _normalize_string_list(raw_item.get("side_effects") or raw_item.get("sideEffects"))
        precautions = _normalize_string_list(raw_item.get("precautions"))

        if not medicine_name:
            continue

        normalized_items.append(
            {
                "medicine_name": medicine_name,
                "medicine_use": medicine_use or NO_DATA_AVAILABLE,
                "side_effects": side_effects or [NO_DATA_AVAILABLE],
                "precautions": precautions or [NO_DATA_AVAILABLE],
                "details": medicine_use or NO_DATA_AVAILABLE,
                "timing": ", ".join(side_effects or [NO_DATA_AVAILABLE]),
                "caution": ", ".join(precautions or [NO_DATA_AVAILABLE]),
                "source": "groq-chat-completions",
            }
        )

    return normalized_items


def _request_json_completion(system_prompt: str, user_prompt: str, max_completion_tokens: int) -> dict:
    api_key = _load_api_key()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": GROQ_MODEL,
        "temperature": 0.2,
        "max_completion_tokens": max_completion_tokens,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    try:
        response = requests.post(
            GROQ_API_URL,
            headers=headers,
            json=payload,
            timeout=GROQ_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except requests.HTTPError as exc:
        error_message = _extract_http_error_message(exc.response)
        raise ExternalMedicalApiError(error_message or "Medical API request failed.") from exc
    except requests.RequestException as exc:
        raise ExternalMedicalApiError(f"Unable to reach the medical API: {exc}") from exc

    try:
        response_payload = response.json()
    except ValueError as exc:
        raise ExternalMedicalApiError("Medical API returned an invalid JSON response.") from exc

    content = (
        response_payload.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    )
    if not content:
        raise ExternalMedicalApiError("Medical API returned an empty response.")

    try:
        parsed_content = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ExternalMedicalApiError("Medical API returned invalid structured data.") from exc

    if not isinstance(parsed_content, dict):
        raise ExternalMedicalApiError("Medical API returned an unexpected response format.")

    return parsed_content


def _load_api_key() -> str:
    for environment_key in ("GROQ_API_KEY", "MEDICAL_API_KEY"):
        api_key = os.environ.get(environment_key, "").strip()
        if api_key:
            return api_key

    raise ExternalMedicalApiError("Medical API key is not configured.", status_code=500)


def _wrap_single_prescription_item(parsed_response: dict) -> list[dict]:
    if parsed_response.get("medicine_name") or parsed_response.get("name"):
        return [parsed_response]
    return []


def _normalize_string_list(value) -> list[str]:
    if isinstance(value, list):
        items = [_clean_text(item) for item in value]
        return [item for item in items if item]
    if isinstance(value, str):
        items = [_clean_text(item) for item in value.split(",")]
        return [item for item in items if item]
    return []


def _normalize_severity(value) -> str:
    normalized = _clean_text(value).lower()
    if normalized == "high":
        return "High"
    if normalized in {"moderate", "medium"}:
        return "Moderate"
    if normalized == "low":
        return "Low"
    return NO_DATA_AVAILABLE


def _clean_text(value) -> str:
    return str(value or "").strip()


def _extract_http_error_message(response) -> str:
    if response is None:
        return ""
    try:
        payload = response.json()
    except ValueError:
        return response.text.strip()

    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error.get("type") or "").strip()
        if isinstance(error, str):
            return error.strip()
        return str(payload.get("message") or "").strip()

    return ""
