def validate(data):
    score = 100
    errors = []

    if not data["course_name"]:
        score -= 20
        errors.append("Missing course name")

    if len(data["units"]) != 4:
        score -= 20
        errors.append("Incorrect number of units")

    # Check each unit
    for unit in data["units"]:

        if len(unit["sections"]) == 0:
            score -= 10
            errors.append(f"Unit {unit['unit_number']} has no sections")

        for section in unit["sections"]:

            if len(section["topics"]) == 0:
                score -= 5
                errors.append(
                    f"{section['name']} has no topics"
                )

    if len(data["textbooks"]) == 0:
        score -= 10
        errors.append("No textbooks found")

    if len(data["reference_books"]) == 0:
        score -= 10
        errors.append("No reference books found")

    if len(data["web_resources"]) == 0:
        score -= 5
        errors.append("No web resources found")

    return {
        "score": max(score, 0),
        "valid": score >= 90,
        "errors": errors
    }