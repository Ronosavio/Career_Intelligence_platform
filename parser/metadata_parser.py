import re

from .utils import split_non_empty_lines


def extract_course_name(text):
    lines = split_non_empty_lines(text)

    for i, line in enumerate(lines):
        if re.search(r"Total\s+Teaching\s+Hours", line, re.IGNORECASE):
            if i > 0:
                return lines[i - 1]
            break

    return None


def extract_teaching_hours(text):
    match = re.search(
        r"Total\s+Teaching\s+Hours\s*:\s*(\d+)",
        text,
        re.IGNORECASE,
    )

    if match:
        return int(match.group(1))

    return None


def extract_hours_per_week(text):
    match = re.search(
        r"No\.?\s*of\s*Hours\s*/\s*Week\s*:\s*(\d+)",
        text,
        re.IGNORECASE,
    )

    if match:
        return int(match.group(1))

    return None
