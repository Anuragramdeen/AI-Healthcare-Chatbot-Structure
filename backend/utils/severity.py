"""Severity scoring logic for symptom and SOS inputs."""

HIGH_SEVERITY_KEYWORDS = {
    "chest pain",
    "shortness of breath",
    "difficulty breathing",
    "cannot breathe",
    "unconscious",
    "fainted",
    "seizure",
    "stroke",
    "heavy bleeding",
    "severe allergic reaction",
}

MEDIUM_SEVERITY_KEYWORDS = {
    "high fever",
    "persistent vomiting",
    "severe headache",
    "dizziness",
    "dehydration",
    "rapid heartbeat",
    "infection",
    "rash",
}


def assess_severity(text: str) -> dict:
    """Return a structured severity result for the provided text."""
    normalized_text = str(text or "").strip().lower()
    matched_high = sorted(keyword for keyword in HIGH_SEVERITY_KEYWORDS if keyword in normalized_text)
    matched_medium = sorted(keyword for keyword in MEDIUM_SEVERITY_KEYWORDS if keyword in normalized_text)

    if matched_high:
        severity = "High"
    elif matched_medium:
        severity = "Medium"
    else:
        severity = "Low"

    return {
        "severity": severity,
        "matched_keywords": matched_high or matched_medium,
        "requires_immediate_attention": severity == "High",
    }
