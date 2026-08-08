import re


def _first_present(data, names, default=None):
    for name in names:
        if name in data and data[name] is not None:
            return data[name]
    return default


def _number_or_none(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        if match:
            number = float(match.group(0))
            return int(number) if number.is_integer() else number
    return None


def _normalize_unit_number(value):
    if value is None:
        return None

    text = str(value).strip().upper()
    for prefix in ("UNIT", "MODULE"):
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
            break
    text = text.replace("-", " ").strip()

    if text.isdigit():
        return str(int(text))

    roman_values = {
        "I": 1,
        "II": 2,
        "III": 3,
        "IV": 4,
        "V": 5,
        "VI": 6,
        "VII": 7,
        "VIII": 8,
        "IX": 9,
        "X": 10,
    }
    return str(roman_values.get(text, text))


def _normalize_canonical_units(raw_units):
    if not isinstance(raw_units, list):
        return []

    units = []
    for raw_unit in raw_units:
        if not isinstance(raw_unit, dict):
            continue

        sections = []
        raw_sections = raw_unit.get("sections", [])
        if isinstance(raw_sections, list):
            for raw_section in raw_sections:
                if not isinstance(raw_section, dict):
                    continue

                topics = raw_section.get("topics", [])
                if topics is None:
                    topics = []
                elif not isinstance(topics, list):
                    topics = [topics]

                sections.append({
                    "name": _first_present(raw_section, ("name", "title")),
                    "topics": topics
                })

        if not sections and ("title" in raw_unit or "topics" in raw_unit):
            topics = raw_unit.get("topics", [])
            if topics is None:
                topics = []
            elif not isinstance(topics, list):
                topics = [topics]
            sections.append({
                "name": raw_unit.get("title"),
                "topics": topics
            })

        units.append({
            "unit_number": _normalize_unit_number(raw_unit.get("unit_number")),
            "hours": _number_or_none(raw_unit.get("hours")),
            "sections": sections
        })

    return units


def normalize_course(raw_course):
    """
    Convert LLM output into the canonical syllabus schema.
    """

    course_name = _first_present(raw_course, (
        "course_name", "course_title", "Name of the Course",
        "Course Name", "Course Title", "Title of the Paper", "Paper", "Title"
    ))

    teaching_hours = _number_or_none(_first_present(raw_course, (
        "teaching_hours", "Total Teaching Hours for course",
        "Total Teaching Hours", "Teaching Hours", "Total Hours"
    )))

    hours_per_week = _number_or_none(_first_present(raw_course, (
        "hours_per_week", "No. of Hours / Week", "No. of Hours per Week",
        "Hours per Week", "Hours/Week", "Teaching Hours per Week"
    )))

    units = _normalize_canonical_units(raw_course.get("units"))

    syllabus = raw_course.get("Syllabus", {})

    if not units and isinstance(syllabus, dict):

        for module_name, module_data in syllabus.items():

            if not isinstance(module_data, dict):
                continue

            # "Module 1" -> "1"
            unit_number = _normalize_unit_number(module_name)

            title = module_data.get("Title")

            hours = _number_or_none(module_data.get("Hours"))

            topics = module_data.get("Topics", [])

            if not isinstance(topics, list):
                topics = [topics]

            section = {
                "name": title,
                "topics": topics
            }

            units.append({
                "unit_number": unit_number,
                "hours": hours,
                "sections": [section]
            })

    reference_books = _first_present(raw_course, (
        "reference_books", "Reference Books", "References", "Suggested Readings"
    ), [])
    textbooks = _first_present(raw_course, (
        "textbooks", "Text Books", "Textbooks"
    ), [])
    web_resources = _first_present(raw_course, (
        "web_resources", "Web Resources"
    ), [])

    if not isinstance(textbooks, list):
        textbooks = [textbooks] if textbooks else []
    if not isinstance(reference_books, list):
        reference_books = [reference_books] if reference_books else []
    if not isinstance(web_resources, list):
        web_resources = [web_resources] if web_resources else []

    return {
        "course_name": course_name,
        "teaching_hours": teaching_hours,
        "hours_per_week": hours_per_week,
        "units": units,
        "textbooks": textbooks,
        "reference_books": reference_books,
        "web_resources": web_resources
    }

def normalize_course_codes(data):
    """
    Convert the LLM's 'Course Codes' structure
    into the canonical schema.
    """

    courses = []

    course_entries = data.get("Course Codes", [])

    if not isinstance(course_entries, list):
        return courses

    for course in course_entries:

        if not isinstance(course, dict):
            continue

        course_name = course.get("Title")

        teaching_hours = course.get(
            "Total Hours"
        )

        hours_per_week = course.get(
            "Hours per week"
        )

        units = []

        syllabus = course.get(
            "Syllabus",
            {}
        )

        if isinstance(syllabus, dict):

            for module_name, module in syllabus.items():

                if not isinstance(module, dict):
                    continue

                unit_number = _normalize_unit_number(module_name)

                topics = module.get(
                    "Topics",
                    []
                )

                if not isinstance(topics, list):
                    topics = [topics]

                units.append({
                    "unit_number": unit_number,
                    "hours": module.get("Hours"),
                    "sections": [
                        {
                            "name": module.get("Title"),
                            "topics": topics
                        }
                    ]
                })

        courses.append({
            "course_name": course_name,
            "teaching_hours": teaching_hours,
            "hours_per_week": hours_per_week,
            "units": units,
            "textbooks": course.get(
                "Text Books",
                []
            ),
            "reference_books": course.get(
                "Reference Books",
                []
            ),
            "web_resources": course.get(
                "Web Resources",
                []
            )
        })

    return courses
    
def normalize_llm_output(data):
    """
    Normalize the complete output returned by the LLM.

    A list is treated as a collection of course dictionaries. A single
    dictionary is treated as one course. Unexpected items are ignored while
    valid course dictionaries are preserved.
    """
    if isinstance(data, list):
        normalized_courses = []

        for course in data:
            if not isinstance(course, dict):
                continue

            if "Course Codes" in course:
                normalized_courses.extend(
                    normalize_course_codes(course)
                )
                continue

            normalized_courses.append(normalize_course(course))

        return normalized_courses

    if isinstance(data, dict):
        if "Course Codes" in data:
            return normalize_course_codes(data)

        return [normalize_course(data)]

    return []

    