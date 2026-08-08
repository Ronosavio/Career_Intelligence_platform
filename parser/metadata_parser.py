import re

from .utils import split_non_empty_lines


def extract_course_name(text):
    lines = split_non_empty_lines(text)

    explicit_pattern = re.compile(
        r"^\s*(?:Name\s+of\s+the\s+Course|Course\s+Title|Course\s+Name|"
        r"Title\s+of\s+the\s+Paper|Paper|Course)\s*[:\-]\s*(.+?)\s*$",
        re.IGNORECASE,
    )

    for line in lines:
        match = explicit_pattern.match(line)
        if match and not re.match(
            r"(?:outcomes|code|credits)\b",
            match.group(1),
            re.IGNORECASE,
        ):
            return match.group(1).strip()

    for i, line in enumerate(lines):
        if re.search(r"^CS-[A-Za-z0-9]+(?:T|P)\b", line):
            if i + 1 < len(lines):
                return f"{line} - {lines[i + 1]}"
            return line

        if re.search(
            r"^\s*(?:CS-[A-Za-z0-9]+(?:T|P)|[A-Z]{2,}[A-Z0-9.-]*)\s*-\s*.+$",
            line,
        ):
            return line

    return None


def extract_teaching_hours(text):
    match = re.search(
        r"(?:Total\s+Teaching\s+Hours(?:\s+for\s+course)?|Total\s+Hours|Teaching\s+Hours)\s*[:\-]?\s*(\d+(?:\.\d+)?)",
        text,
        re.IGNORECASE,
    )

    if match:
        value = float(match.group(1))
        return int(value) if value.is_integer() else value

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
