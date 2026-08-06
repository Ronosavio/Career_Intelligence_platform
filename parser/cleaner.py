try:
    from .metadata_parser import (
        extract_course_name,
        extract_hours_per_week,
        extract_teaching_hours,
    )
    from .pdf_reader import read
    from .unit_parser import extract_units
    from .utils import normalize_text
    from .web_parser import (
        extract_reference_books,
        extract_textbooks,
        extract_web_resources,
    )
except ImportError:
    from metadata_parser import (
        extract_course_name,
        extract_hours_per_week,
        extract_teaching_hours,
    )
    from pdf_reader import read
    from unit_parser import extract_units
    from utils import normalize_text
    from web_parser import (
        extract_reference_books,
        extract_textbooks,
        extract_web_resources,
    )


def clean_pdf():
    text = read()
    text = normalize_text(text)

    course_name = extract_course_name(text)
    teaching_hours = extract_teaching_hours(text)
    hours_per_week = extract_hours_per_week(text)
    units = extract_units(text)
    textbooks = extract_textbooks(text)
    reference_books = extract_reference_books(text)
    web_resources = extract_web_resources(text)

    return {
        "course_name": course_name,
        "teaching_hours": teaching_hours,
        "hours_per_week": hours_per_week,
        "units": units,
        "textbooks": textbooks,
        "reference_books": reference_books,
        "web_resources": web_resources,
    }
