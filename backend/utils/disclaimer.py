"""Shared medical disclaimer utilities."""

MEDICAL_DISCLAIMER = "This is not a medical diagnosis. Please consult a doctor."


def get_disclaimer() -> str:
    return MEDICAL_DISCLAIMER


def append_disclaimer(payload: dict) -> dict:
    response = dict(payload)
    response["disclaimer"] = MEDICAL_DISCLAIMER
    return response
