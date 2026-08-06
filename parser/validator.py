def validate(data):
    """Validate a parsed course payload with a simple score-based heuristic."""
    score = 100
    errors = []

    if not data.get("course_name"):
        score -= 20
        errors.append("Missing course name")

    if len(data.get("units", [])) != 4:
        score -= 20
        errors.append("Incorrect number of units")

    for unit in data.get("units", []):
        if len(unit.get("sections", [])) == 0:
            score -= 10
            errors.append(f"Unit {unit.get('unit_number')} has no sections")

        for section in unit.get("sections", []):
            if len(section.get("topics", [])) == 0:
                score -= 5
                errors.append(f"{section.get('name')} has no topics")

    if len(data.get("textbooks", [])) == 0:
        score -= 10
        errors.append("No textbooks found")

    if len(data.get("reference_books", [])) == 0:
        score -= 10
        errors.append("No reference books found")

    if len(data.get("web_resources", [])) == 0:
        score -= 5
        errors.append("No web resources found")

    return {
        "score": max(score, 0),
        "valid": score >= 90,
        "errors": errors,
    }