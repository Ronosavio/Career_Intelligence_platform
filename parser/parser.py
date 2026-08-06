from . import cleaner, course_splitter, metadata_parser, unit_parser, validator
from .book_parser import parse_books
from .pdf_reader import read
from .web_parser import parse_web_resources


def parse_document(source):
    """Parse a syllabus PDF into a list of structured course objects."""
    raw_text = read(source)
    cleaned_text = cleaner.clean_text(raw_text)
    course_blocks = course_splitter.split_courses(cleaned_text)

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


def parse_syllabus(source):
    return parse_document(source)
