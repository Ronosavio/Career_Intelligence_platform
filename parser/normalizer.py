import os
import re

DEBUG_PIPELINE = os.getenv("CAREER_PARSER_DEBUG", "0") == "1"

# ---------------------------------------------------------------------------
# Alias tuples
# ---------------------------------------------------------------------------

COURSE_NAME_ALIASES = (
    "course_name", "course_title", "Name of the Course",
    "Course Name", "Course Title", "Title of the Course",
    "Title of the Paper", "Paper Title", "Name of Paper", "Paper", "Title",
    "name", "Name",
)

TEACHING_HOURS_ALIASES = (
    "teaching_hours", "total_teaching_hours", "Total Teaching Hours for course",
    "Total Teaching Hours", "Teaching Hours", "Total Hours", "total_hours",
)

HOURS_PER_WEEK_ALIASES = (
    "hours_per_week", "No. of Hours / Week", "No. of Hours per Week",
    "Hours per Week", "Hours/Week", "Hrs per week", "Hrs/Week",
    "Teaching Hours per Week", "teaching_hours_per_week", "weekly_hours",
)

UNIT_CONTAINER_ALIASES = (
    "units", "Units", "Modules", "Module", "Unit", "Chapters", "Chapter",
    "syllabus_modules", "Syllabus Modules", "syllabusModules",
    "modules", "unit", "chapter", "chapters",
)

UNIT_NUMBER_ALIASES = (
    "unit_number", "module_number", "unit", "module", "number",
    "Unit No", "Unit Number", "Module No", "Module Number",
)

UNIT_TITLE_ALIASES = (
    "unit_title", "Unit Title", "unit_name", "Unit Name",
    "title", "Title", "name", "Name",
    "module_title", "Module Title", "module_name", "Module Name",
)

UNIT_HOURS_ALIASES = (
    "hours", "Hours", "duration_hours", "durationHours",
    "no_of_hours", "No. of Hours", "No of Hours",
    "number_of_hours", "total_hours", "teaching_hours",
    "no0f_hours", "no_of_hrs", "hrs", "Hrs",
    "duration", "Duration", "Duration Hours",
)

TOPIC_ALIASES = (
    "topics", "Topics", "topic", "Topic",
    "syllabus_topics", "syllabusTopics",
    "subtopics", "Subtopics", "content", "Content", "items", "Items",
)

TEXTBOOK_ALIASES = (
    "textbooks", "Textbooks", "Text Books", "textbook", "books",
    "Text Books Recommended", "Recommended Textbooks",
)

REFERENCE_BOOK_ALIASES = (
    "reference_books", "Reference Books", "References",
    "Suggested Readings", "referencebooks", "referenceBooks",
    "Reference Textbooks",
)

WEB_RESOURCE_ALIASES = (
    "web_resources", "Web Resources", "Web resources",
    "Websites", "Online Resources", "Resources",
)

GARBAGE_BOOK_LABELS = frozenset({
    "referencebooks", "reference_books", "reference books",
    "textbooks", "text books", "textbook", "books",
    "bibliography", "references", "suggested readings",
})


def _debug(msg):
    if DEBUG_PIPELINE:
        print(msg)


def _first_present(data, names, default=None):
    if not isinstance(data, dict):
        return default
    for name in names:
        if name in data and data[name] is not None:
            value = data[name]
            if value == "":
                continue
            return value
    return default


def _clean_scalar(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = re.sub(r"\s+", " ", value).strip()
        return value or None
    return value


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
    for prefix in ("UNIT", "MODULE", "CHAPTER"):
        if text.startswith(prefix):
            text = text[len(prefix):].strip(" :-")
            break
    text = text.replace("-", " ").strip()

    if text.isdigit():
        return str(int(text))

    roman_values = {
        "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5,
        "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10,
    }
    if text in roman_values:
        return str(roman_values[text])
    return str(text)


def _unit_number_from_title(title):
    if not title:
        return None
    match = re.search(
        r"(?:unit|module|chapter)\s*[-:]?\s*([IVXLC]+|\d+)",
        str(title),
        flags=re.IGNORECASE,
    )
    if match:
        return _normalize_unit_number(match.group(1))
    return None


def _extract_unit_hours(raw_unit, unit_index=None):
    for alias in UNIT_HOURS_ALIASES:
        if alias not in raw_unit or raw_unit[alias] is None:
            continue
        hours = _number_or_none(raw_unit[alias])
        if hours is not None:
            if alias not in ("hours", "Hours"):
                label = unit_index if unit_index is not None else "?"
                _debug(f"Unit {label} hours recovered from '{alias}': {hours}")
            return hours
    return None


def _normalize_topics(topics):
    if topics is None:
        return []
    if isinstance(topics, str):
        text = topics.strip()
        if not text:
            return []
        parts = re.split(r"\s*(?:•|\u2022|\n[-*])\s*", text)
        return [part.strip(" -•\t") for part in parts if part.strip(" -•\t")]
    if isinstance(topics, list):
        result = []
        for topic in topics:
            if isinstance(topic, str):
                topic = topic.strip()
                if topic:
                    result.append(topic)
            elif isinstance(topic, dict):
                value = _clean_scalar(_first_present(
                    topic, ("name", "Name", "title", "Title", "topic", "Topic",
                            "description", "Description")
                ))
                if value:
                    result.append(value)
        return result
    return []


def _normalize_sections(raw_sections):
    if raw_sections is None:
        return []
    if isinstance(raw_sections, dict):
        raw_sections = [raw_sections]
    if not isinstance(raw_sections, list):
        return []

    sections = []
    for raw_section in raw_sections:
        if isinstance(raw_section, str):
            sections.append({"name": raw_section.strip(), "topics": []})
            continue
        if not isinstance(raw_section, dict):
            continue
        sections.append({
            "name": _clean_scalar(_first_present(
                raw_section, ("name", "Name", "title", "Title", "section_name", "Section Name")
            )),
            "topics": _normalize_topics(_first_present(raw_section, TOPIC_ALIASES, [])),
        })
    return sections


def _normalize_canonical_units(raw_units):
    if raw_units is None:
        return []

    if isinstance(raw_units, dict):
        raw_units = [
            {"unit_number": key, **value} if isinstance(value, dict)
            else {"unit_number": key, "title": value}
            for key, value in raw_units.items()
        ]

    if isinstance(raw_units, dict):
        raw_units = [raw_units]

    if not isinstance(raw_units, list):
        return []

    units = []
    for index, raw_unit in enumerate(raw_units, start=1):
        if not isinstance(raw_unit, dict):
            continue

        unit_number = _first_present(raw_unit, UNIT_NUMBER_ALIASES)
        title = _clean_scalar(_first_present(raw_unit, UNIT_TITLE_ALIASES))

        if unit_number is None:
            unit_number = _unit_number_from_title(title)
        if unit_number is None:
            unit_number = str(index)
        else:
            unit_number = str(unit_number)
            match = re.search(
                r"(?:unit|module|chapter)?\s*(\d+|[IVXLC]+)",
                unit_number,
                flags=re.IGNORECASE,
            )
            if match:
                unit_number = _normalize_unit_number(match.group(1))

        hours = _extract_unit_hours(raw_unit, unit_index=unit_number)

        sections = _normalize_sections(_first_present(raw_unit, ("sections", "Sections"), []))
        topics = _normalize_topics(_first_present(raw_unit, TOPIC_ALIASES, []))

        if not sections and (title is not None or topics):
            sections.append({"name": title, "topics": topics})
        elif sections and topics and not sections[0].get("topics"):
            sections[0]["topics"] = topics
        elif not sections and topics:
            sections.append({"name": None, "topics": topics})

        units.append({
            "unit_number": unit_number,
            "hours": hours,
            "sections": sections,
        })

    return units


def _is_garbage_book(text):
    if not isinstance(text, str):
        return True
    normalized = re.sub(r"\s+", " ", text).strip().lower()
    return not normalized or normalized in GARBAGE_BOOK_LABELS


def _format_structured_book(item):
    title = _clean_scalar(_first_present(item, ("title", "Title", "name", "Name")))
    authors_raw = _first_present(item, ("authors", "Authors", "author", "Author"))
    if isinstance(authors_raw, str):
        authors = [authors_raw]
    elif isinstance(authors_raw, list):
        authors = [str(a).strip() for a in authors_raw if a]
    else:
        authors = []

    edition_year = _first_present(
        item, ("edition_year", "Edition Year", "year", "Year", "edition", "Edition")
    )
    publisher = _clean_scalar(_first_present(item, ("publisher", "Publisher")))

    parts = []
    if title:
        parts.append(title)
    if authors:
        parts.append(", ".join(authors))
    if edition_year is not None:
        parts.append(str(edition_year).strip())
    if publisher:
        parts.append(publisher)

    return " — ".join(parts) if parts else None


def _split_book_text(text):
    text = text.strip()
    if not text or _is_garbage_book(text):
        return []

    parts = re.split(r"(?:\n|•|\u2022)\s*(?=\d*\.?\s*[A-Z])", text)
    result = []
    for part in parts:
        part = re.sub(r"^\d+\.\s*", "", part.strip()).strip(" -•")
        if part and not _is_garbage_book(part):
            result.append(part)
    return result


def _remove_duplicate_strings(items):
    result = []
    seen = set()
    for item in items:
        if not isinstance(item, str):
            continue
        item = item.strip()
        if not item:
            continue
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _normalize_books(value):
    if value is None:
        return []
    if isinstance(value, str):
        return _remove_duplicate_strings(_split_book_text(value))
    if not isinstance(value, list):
        return []

    books = []
    for item in value:
        if isinstance(item, str):
            if _is_garbage_book(item):
                continue
            books.extend(_split_book_text(item))
        elif isinstance(item, dict):
            formatted = _format_structured_book(item)
            if formatted and not _is_garbage_book(formatted):
                books.append(formatted)

    return _remove_duplicate_strings(books)


def _normalize_web_resources(resources):
    if resources is None:
        return []
    if isinstance(resources, dict):
        resources = [resources]
    if isinstance(resources, str):
        resources = [resources]
    if not isinstance(resources, list):
        return []

    normalized = []
    for resource in resources:
        if isinstance(resource, dict):
            url = _first_present(resource, ("url", "URL", "link", "Link"))
            title = _first_present(resource, ("title", "Title", "name", "Name"))
            normalized.append({
                "url": _clean_scalar(url),
                "title": _clean_scalar(title),
            })
        elif isinstance(resource, str):
            url_match = re.search(r"https?://[^\s\"<>]+", resource)
            if url_match:
                url = url_match.group(0)
                title = resource.replace(url, "").strip(" -:|")
            else:
                url = None
                title = resource.strip()
            normalized.append({"url": url, "title": title or None})
    return normalized


def normalize_course(raw_course):
    """Convert LLM or regex-adjacent output into the canonical syllabus schema."""
    if not isinstance(raw_course, dict):
        return _empty_course()

    course_name = _clean_scalar(_first_present(raw_course, COURSE_NAME_ALIASES))
    teaching_hours = _number_or_none(_first_present(raw_course, TEACHING_HOURS_ALIASES))
    hours_per_week = _number_or_none(_first_present(raw_course, HOURS_PER_WEEK_ALIASES))

    units = _normalize_canonical_units(_first_present(raw_course, UNIT_CONTAINER_ALIASES))

    syllabus = raw_course.get("Syllabus", {})
    if not units and isinstance(syllabus, dict):
        for module_name, module_data in syllabus.items():
            if not isinstance(module_data, dict):
                continue
            unit_number = _normalize_unit_number(module_name)
            title = module_data.get("Title")
            hours = _number_or_none(module_data.get("Hours"))
            topics = _normalize_topics(module_data.get("Topics", []))
            units.append({
                "unit_number": unit_number,
                "hours": hours,
                "sections": [{"name": title, "topics": topics}],
            })

    textbooks = _normalize_books(_first_present(raw_course, TEXTBOOK_ALIASES, []))
    reference_books = _normalize_books(_first_present(raw_course, REFERENCE_BOOK_ALIASES, []))
    web_resources = _normalize_web_resources(_first_present(raw_course, WEB_RESOURCE_ALIASES, []))

    return {
        "course_name": course_name,
        "teaching_hours": teaching_hours,
        "hours_per_week": hours_per_week,
        "units": units,
        "textbooks": textbooks,
        "reference_books": reference_books,
        "web_resources": web_resources,
    }


def _empty_course():
    return {
        "course_name": None,
        "teaching_hours": None,
        "hours_per_week": None,
        "units": [],
        "textbooks": [],
        "reference_books": [],
        "web_resources": [],
    }


def is_meaningful_course(course):
    if not isinstance(course, dict):
        return False
    if course.get("course_name"):
        return True
    if course.get("teaching_hours") is not None:
        return True
    if course.get("hours_per_week") is not None:
        return True
    if course.get("units"):
        return True
    if course.get("textbooks"):
        return True
    if course.get("reference_books"):
        return True
    return False


def normalize_course_codes(data):
    """Convert the LLM's 'Course Codes' structure into the canonical schema."""
    courses = []
    course_entries = data.get("Course Codes", [])
    if not isinstance(course_entries, list):
        return courses

    for course in course_entries:
        if not isinstance(course, dict):
            continue

        units = []
        syllabus = course.get("Syllabus", {})
        if isinstance(syllabus, dict):
            for module_name, module in syllabus.items():
                if not isinstance(module, dict):
                    continue
                units.append({
                    "unit_number": _normalize_unit_number(module_name),
                    "hours": _number_or_none(module.get("Hours")),
                    "sections": [{
                        "name": module.get("Title"),
                        "topics": _normalize_topics(module.get("Topics", [])),
                    }],
                })

        courses.append({
            "course_name": course.get("Title"),
            "teaching_hours": _number_or_none(course.get("Total Hours")),
            "hours_per_week": _number_or_none(course.get("Hours per week")),
            "units": units,
            "textbooks": _normalize_books(course.get("Text Books", [])),
            "reference_books": _normalize_books(course.get("Reference Books", [])),
            "web_resources": _normalize_web_resources(course.get("Web Resources", [])),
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
                normalized_courses.extend(normalize_course_codes(course))
                continue
            normalized = normalize_course(course)
            if is_meaningful_course(normalized):
                normalized_courses.append(normalized)
        return normalized_courses

    if isinstance(data, dict):
        if "Course Codes" in data:
            return normalize_course_codes(data)
        normalized = normalize_course(data)
        return [normalized] if is_meaningful_course(normalized) else []

    return []
