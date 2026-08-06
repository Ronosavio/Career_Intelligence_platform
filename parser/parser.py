from . import cleaner, course_splitter, metadata_parser, unit_parser, validator
from .book_parser import parse_books
from .pdf_reader import read
from .web_parser import parse_web_resources
import llm.llm_parser as llm_parser

VALIDATION_THRESHOLD = 90
LLM_FALLBACK_THRESHOLD = 80


def parse_document(source):
    """Parse a syllabus PDF into a list of structured course objects."""
    raw_text = read(source)
    parsed_courses = _parse_courses_from_text(raw_text)

    should_use_llm = _should_use_llm_fallback(parsed_courses)
    if should_use_llm:
        print("llm initiated...")
        llm_courses = llm_parser.parse_with_llm(raw_text)
        if llm_courses:
            validated_courses = _validate_payloads(llm_courses)
            for course in validated_courses:
                course["used_llm_fallback"] = True
            return validated_courses

    for course in parsed_courses:
        course["used_llm_fallback"] = False

    return parsed_courses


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
        payload["validation"] = validator.validate(payload)
        parsed_courses.append(payload)

    return parsed_courses


def _should_reject_blocks(course_blocks):
    if not course_blocks:
        return False

    small_blocks = [block for block in course_blocks if len(block.splitlines()) < 20]
    if len(course_blocks) >= 8 and len(small_blocks) / len(course_blocks) >= 0.7:
        return True

    return False


def _validate_payloads(payloads):
    validated = []
    for payload in payloads:
        payload["validation"] = validator.validate(payload)
        validated.append(payload)
    return validated


def _should_use_llm_fallback(parsed_courses):
    if not parsed_courses:
        return True

    insufficient_scores = False
    missing_names = True

    for course in parsed_courses:
        score = course.get("validation", {}).get("score", 0)
        if score < LLM_FALLBACK_THRESHOLD or score < VALIDATION_THRESHOLD:
            insufficient_scores = True

        if course.get("course_name"):
            missing_names = False

    return True if insufficient_scores or missing_names else False


def parse_syllabus(source):
    return parse_document(source)
