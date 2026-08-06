import re

from .utils import split_non_empty_lines


def extract_course_name(text):
    lines = split_non_empty_lines(text)

    for i, line in enumerate(lines):
        if re.search(r"^CS-[A-Za-z0-9]+(?:T|P)\b", line):
            if i + 1 < len(lines):
                return f"{line} - {lines[i + 1]}"
            return line

        if re.search(r"^\s*([A-Za-z0-9&/().-]+\s*-\s*.+)$", line):
            return line

        if re.search(r"Total\s+Teaching\s+Hours", line, re.IGNORECASE):
            if i > 0:
                return lines[i - 1]
            break

    return None


def extract_teaching_hours(text):
    match = re.search(
        r"(?:Total\s+Teaching\s+Hours|Total\s+Hours)\s*[:\-]?\s*(\d+)",
        text,
        re.IGNORECASE,
    )

    if match:
        return int(match.group(1))

    return None


def extract_hours_per_week(text):
    match = re.search(
        r"(?:Hours\s*/\s*Week|Hours\s+Per\s+Week|Hrs\s*/\s*Week)\s*[:\-]?\s*(\d+)",
        text,
        re.IGNORECASE,
    )

    if match:
        return int(match.group(1))

    return None


def parse_metadata(text):
    """Parse the common metadata fields for a single course block."""
    return {
        "course_name": extract_course_name(text),
        "teaching_hours": extract_teaching_hours(text),
        "hours_per_week": extract_hours_per_week(text),
    }
