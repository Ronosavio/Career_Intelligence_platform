import re


def validate(data, source_text=None):
    """Validate structural extraction quality without assuming syllabus size."""
    score = 100
    errors = []
    warnings = []

    if not data.get("course_name"):
        score -= 30
        errors.append("Missing course name")

    units = data.get("units", [])
    if not isinstance(units, list) or not units:
        score -= 25
        errors.append("No units found")

    for unit in units if isinstance(units, list) else []:
        unit_number = unit.get("unit_number")
        if not unit_number:
            score -= 10
            errors.append("Unit missing unit number")

        hours = unit.get("hours")
        if hours is not None and (
            isinstance(hours, bool) or not isinstance(hours, (int, float)) or hours < 0
        ):
            score -= 10
            errors.append(f"Unit {unit_number} has invalid hours")

        sections = unit.get("sections", [])
        if not isinstance(sections, list) or not sections:
            score -= 10
            errors.append(f"Unit {unit_number} has no sections")
            continue

        for section in sections:
            if not isinstance(section, dict):
                score -= 5
                errors.append(f"Unit {unit_number} has an invalid section")
                continue

            section_name = section.get("name")
            topics = section.get("topics", [])
            if not section_name and not topics:
                score -= 5
                errors.append(f"Unit {unit_number} has an empty section")

    # Optional sections and scalar metadata may be absent without failing validation.
    if source_text is not None:
        optional_checks = (
            ("textbooks", r"^\s*(?:Text\s*Books?|Textbooks?)\s*[:\-]", "textbooks"),
            (
                "reference_books",
                r"^\s*(?:Reference\s*Books?|Books?\s*For\s*Reference)\s*[:\-]",
                "reference books",
            ),
            ("web_resources", r"^\s*Web\s*Resources?\s*[:\-]", "web resources"),
        )
        for field, pattern, label in optional_checks:
            if re.search(pattern, source_text, re.IGNORECASE) and not data.get(field):
                score -= 5
                warnings.append(f"{label.title()} section found but no entries extracted")

        scalar_checks = (
            ("teaching_hours", r"(?:Total\s+Teaching\s+Hours|Total\s+Hours)\s*[:\-]?\s*\d+", "teaching hours"),
            ("hours_per_week", r"(?:Hrs?\s*(?:per|/)\s*week|Hours\s*(?:per|/)\s*week)\s*[:\-]?\s*\d+", "hours per week"),
        )
        for field, pattern, label in scalar_checks:
            if re.search(pattern, source_text, re.IGNORECASE) and data.get(field) is None:
                score -= 5
                warnings.append(f"{label.title()} found but not extracted")

    missing_fields = []
    if not data.get("course_name"):
        missing_fields.append("course_name")
    if not isinstance(data.get("units"), list) or not data.get("units"):
        missing_fields.append("units")
    return {
        "score": max(score, 0),
        "valid": score >= 90 and not errors,
        "errors": errors,
        "warnings": warnings,
        "missing_fields": missing_fields,
    }