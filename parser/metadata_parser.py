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

    for line in lines:
        if re.match(r"^\s*[A-Z]{2,}[A-Z0-9.-]*(?:T|P)?\s*-\s*[^:]+$", line):
            return line.strip()

    return None


def extract_teaching_hours(text):
    match = re.search(
        r"(?:Total\s+(?:No\.\s+of\s+)?Teaching\s+Hours(?:\s+for\s+course)?|Teaching\s+Hours(?![ \t]*(?:per|/)[ \t]*week)|Total\s+Hours)[ \t]*[:\-]?[ \t]*(\d+(?:\.\d+)?)[ \t]*(?:hrs?\.?|hours?)?",
        text,
        re.IGNORECASE,
    )

    if match:
        value = float(match.group(1))
        return int(value) if value.is_integer() else value

    labeled_values = _values_after_label(
        text,
        r"Total\s+(?:No\.\s+of\s+)?Teaching\s+Hours(?:\s+for\s+course)?",
    )
    if labeled_values:
        return labeled_values[-1]

    standalone = re.search(
        r"^\s*(\d+(?:\.\d+)?)\s*(?:hrs?\.?|hours?)\s*$",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if standalone:
        value = float(standalone.group(1))
        return int(value) if value.is_integer() else value

    return None


def extract_hours_per_week(text):
    match = re.search(
        r"(?:No\.\s+of\s+)?(?:Hrs?[ \t]*(?:per|/)[ \t]*week|Hours[ \t]*(?:per|/)[ \t]*week)[ \t]*[:\-]?[ \t]*(\d+(?:\.\d+)?)",
        text,
        re.IGNORECASE,
    )

    if match:
        value = float(match.group(1))
        return int(value) if value.is_integer() else value

    labeled_values = _values_after_label(
        text,
        r"(?:No\.\s+of\s+)?(?:Hrs?|Hours)\s+(?:per|/)\s+week",
    )
    if labeled_values:
        return labeled_values[0]

    return None


def _values_after_label(text, label_pattern):
    label = re.search(label_pattern, text, re.IGNORECASE)
    if not label:
        return []

    values = []
    for line in text[label.end():].splitlines()[:4]:
        if re.match(r"\s*(?:module|unit|chapter|paper)\b", line, re.IGNORECASE):
            break
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hrs?\.?|hours?)", line, re.IGNORECASE)
        if match:
            value = float(match.group(1))
            values.append(int(value) if value.is_integer() else value)
    return values


def parse_metadata(text):
    """Parse the common metadata fields for a single course block."""
    return {
        "course_name": extract_course_name(text),
        "teaching_hours": extract_teaching_hours(text),
        "hours_per_week": extract_hours_per_week(text),
    }
