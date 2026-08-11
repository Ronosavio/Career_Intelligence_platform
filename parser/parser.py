import json
import os

from . import cleaner, course_splitter, metadata_parser, unit_parser, validator
from .book_parser import parse_books
from .pdf_reader import read
from .web_parser import parse_web_resources
import llm.llm_parser as llm_parser
from .normalizer import normalize_llm_output

VALIDATION_THRESHOLD = 90
LLM_FALLBACK_THRESHOLD = 80
DEBUG_PIPELINE = os.getenv("CAREER_PARSER_DEBUG", "1") == "1"


def parse_document(source):
    """Parse a syllabus PDF into a list of structured course objects."""
    raw_text = read(source)
    parsed_courses = _parse_courses_from_text(raw_text)
    _debug("REGEX RESULT", parsed_courses)
    _debug_validation("VALIDATION BEFORE LLM", parsed_courses)

    should_use_llm = _should_use_llm_fallback(parsed_courses)
    if should_use_llm:
        _debug("LLM FALLBACK TRIGGERED")
        cleaned_text = cleaner.clean_text(raw_text)
        course_blocks = course_splitter.split_courses(cleaned_text)
        if not course_blocks:
            course_blocks = [cleaned_text]

        llm_courses = []
        for index, course in enumerate(parsed_courses or [{}]):
            course_block = course_blocks[index] if index < len(course_blocks) else cleaned_text
            missing_fields = course.get("validation", {}).get("missing_fields", [])
            _debug("LLM INPUT / course block", course_block)
            llm_courses.extend(
                llm_parser.parse_with_llm(
                    course_block,
                    course_block=course_block,
                    missing_fields=missing_fields,
                )
            )
        if not parsed_courses:
            _debug("LLM INPUT / course block", cleaned_text)
            llm_courses = llm_parser.parse_with_llm(cleaned_text, course_block=cleaned_text)
        llm_courses = normalize_llm_output(llm_courses)
        validated_llm_courses = _validate_payloads(llm_courses, raw_text)
        _debug("NORMALIZED LLM RESULT", validated_llm_courses)
        _debug_validation("LLM VALIDATION", validated_llm_courses)

        llm_has_valid_course = any(
            course.get("validation", {}).get("valid")
            for course in validated_llm_courses
        )
        if validated_llm_courses or parsed_courses:
            merged_courses = _merge_course_results(parsed_courses, llm_courses)
            _debug("MERGED RESULT", merged_courses)
            validated_courses = _validate_payloads(merged_courses, raw_text)
            _debug_validation("FINAL VALIDATION", validated_courses)
            for course in validated_courses:
                course["used_llm_fallback"] = True
            return validated_courses

        _debug("LLM RECOVERY EMPTY OR INVALID")
        _debug_validation("FINAL VALIDATION", parsed_courses)

    for course in parsed_courses:
        course["used_llm_fallback"] = False

    return parsed_courses


def _debug(title, payload=None):
    if not DEBUG_PIPELINE:
        return
    print(f"\n{title}\n{'-' * len(title)}")
    if payload is not None:
        print(json.dumps(payload, indent=2, default=str))


def _debug_validation(title, courses):
    if not DEBUG_PIPELINE:
        return
    print(f"\n{title}\n{'-' * len(title)}")
    for index, course in enumerate(courses, start=1):
        result = course.get("validation", {})
        print(
            f"Course {index}: {course.get('course_name')} | "
            f"Units: {len(course.get('units', []))} | "
            f"Score: {result.get('score')} | "
            f"Valid: {result.get('valid')} | "
            f"Errors: {result.get('errors', [])} | "
            f"Warnings: {result.get('warnings', [])}"
        )
        for unit in course.get("units", []):
            sections = unit.get("sections", [])
            title = sections[0].get("name") if sections else None
            print(
                f"  Unit {unit.get('unit_number')}: {title} - "
                f"{unit.get('hours')} hrs"
            )


def _merge_course_results(regex_courses, llm_courses):
    if not regex_courses:
        return llm_courses

    merged = []
    for index, regex_course in enumerate(regex_courses):
        llm_course = llm_courses[index] if index < len(llm_courses) else {}
        merged.append(_merge_course(regex_course, llm_course))

    if len(llm_courses) > len(regex_courses):
        merged.extend(llm_courses[len(regex_courses):])
    return merged


def _merge_course(regex_course, llm_course):
    result = {
        "course_name": regex_course.get("course_name"),
        "teaching_hours": regex_course.get("teaching_hours"),
        "hours_per_week": regex_course.get("hours_per_week"),
        "units": regex_course.get("units", []),
        "textbooks": regex_course.get("textbooks", []),
        "reference_books": regex_course.get("reference_books", []),
        "web_resources": regex_course.get("web_resources", []),
    }

    for field in ("course_name", "teaching_hours", "hours_per_week"):
        if _missing_value(result[field]) and not _missing_value(llm_course.get(field)):
            result[field] = llm_course[field]

    for field in ("textbooks", "reference_books"):
        result[field] = _merge_string_lists(result[field], llm_course.get(field, []))

    if not result["web_resources"] and llm_course.get("web_resources"):
        result["web_resources"] = llm_course["web_resources"]
    elif result["web_resources"] and llm_course.get("web_resources"):
        result["web_resources"] = _merge_web_resources(
            result["web_resources"], llm_course["web_resources"]
        )

    result["units"] = _merge_units(result["units"], llm_course.get("units", []))
    return result


def _merge_string_lists(regex_items, llm_items):
    if not regex_items:
        return llm_items or []
    if not llm_items:
        return regex_items

    merged = list(regex_items)
    seen = {item.lower() for item in merged if isinstance(item, str)}
    for item in llm_items:
        if not isinstance(item, str):
            continue
        key = item.lower()
        if key not in seen:
            merged.append(item)
            seen.add(key)
    return merged


def _merge_web_resources(regex_resources, llm_resources):
    merged = list(regex_resources)
    seen = {
        (resource.get("url"), resource.get("title"))
        for resource in merged
        if isinstance(resource, dict)
    }
    for resource in llm_resources:
        if not isinstance(resource, dict):
            continue
        key = (resource.get("url"), resource.get("title"))
        if key not in seen:
            merged.append(resource)
            seen.add(key)
    return merged


def _merge_units(regex_units, llm_units):
    if not regex_units:
        return llm_units
    if not llm_units:
        return regex_units

    result = [dict(unit) for unit in regex_units]
    by_number = {unit.get("unit_number"): unit for unit in result}
    for llm_unit in llm_units:
        existing = by_number.get(llm_unit.get("unit_number"))
        if existing is None:
            result.append(llm_unit)
            continue

        if _missing_value(existing.get("hours")) and not _missing_value(llm_unit.get("hours")):
            existing["hours"] = llm_unit["hours"]
        existing_sections = existing.get("sections", [])
        llm_sections = llm_unit.get("sections", [])
        if not existing_sections and llm_sections:
            existing["sections"] = llm_sections
        elif existing_sections and llm_sections:
            _merge_sections(existing_sections, llm_sections)
    return result


def _merge_sections(regex_sections, llm_sections):
    for index, llm_section in enumerate(llm_sections):
        if index >= len(regex_sections):
            regex_sections.append(llm_section)
            continue
        regex_section = regex_sections[index]
        if _missing_value(regex_section.get("name")) and not _missing_value(llm_section.get("name")):
            regex_section["name"] = llm_section["name"]
        if not regex_section.get("topics") and llm_section.get("topics"):
            regex_section["topics"] = llm_section["topics"]
def _missing_value(value):
    return value is None or value == "" or value == []


def _parse_courses_from_text(raw_text):
    cleaned_text = cleaner.clean_text(raw_text)
    course_blocks = course_splitter.split_courses(cleaned_text)

    if _should_reject_blocks(course_blocks):
        return []

    parsed_courses = []
    for course_text in course_blocks:
        metadata = metadata_parser.parse_metadata(course_text)
        units = unit_parser.parse_units(course_text)
        books = parse_books(course_text)
        web_resources = parse_web_resources(course_text)

        payload = {
            **metadata,
            "units": units,
            "textbooks": books["textbooks"],
            "reference_books": books["reference_books"],
            "web_resources": web_resources,
        }
        payload["validation"] = validator.validate(payload, course_text)
        parsed_courses.append(payload)

    return parsed_courses


def _should_reject_blocks(course_blocks):
    if not course_blocks:
        return False

    small_blocks = [block for block in course_blocks if len(block.splitlines()) < 20]
    if len(course_blocks) >= 8 and len(small_blocks) / len(course_blocks) >= 0.7:
        return True

    return False


def _validate_payloads(payloads, source_text=None):
    validated = []
    for payload in payloads:
        payload["validation"] = validator.validate(payload, source_text)
        validated.append(payload)
    return validated


def _should_use_llm_fallback(parsed_courses):
    if not parsed_courses:
        return True




    return any(
        course.get("validation", {}).get("missing_fields")
        or course.get("validation", {}).get("score", 0) < LLM_FALLBACK_THRESHOLD
        for course in parsed_courses
    )


def parse_syllabus(source):
    return parse_document(source)
