import re

from .utils import normalize_body


UNIT_PATTERN = re.compile(
    r"""
    ^\s*(?:module|unit|chapter|paper)\s*(?:no\.?\s*)?[-:]?\s*
    (?P<number>[ivx]+|\d+)\s*(?:[:\-]\s*)?
    (?P<title>.*?)
    (?:\s*[\[(]\s*(?P<hours>\d+(?:\.\d+)?)\s*(?:hrs?\.?|hours?)\s*[\])])?
    \s*$
    """,
    re.IGNORECASE | re.MULTILINE | re.VERBOSE,
)

UNIT_BOUNDARY_PATTERN = re.compile(
    r"""
    ^\s*(?:module|unit|chapter|paper)\s*(?:no\.?\s*)?[-:]?\s*(?:[ivx]+|\d+)
    | ^\s*(?:text\s*books?|textbooks?|reference\s*books?|references?|suggested\s*readings?|web\s*resources?)\s*:
    """,
    re.IGNORECASE | re.MULTILINE | re.VERBOSE,
)

HEADING_PATTERN = re.compile(
    r"(?:^|(?<=[.!?])\s+)([A-Z][A-Za-z0-9/&()\- ]{1,80}?)\s*:",
    re.VERBOSE,
)


def extract_units(text):
    units = []
    headings = list(UNIT_PATTERN.finditer(text or ""))

    for index, heading in enumerate(headings):
        body_start = heading.end()
        next_heading = headings[index + 1] if index + 1 < len(headings) else None
        next_boundary = UNIT_BOUNDARY_PATTERN.search(text, body_start)
        candidates = [match.start() for match in (next_heading, next_boundary) if match]
        body_end = min(candidates) if candidates else len(text)

        body_clean = normalize_body(text[body_start:body_end])
        sections = parse_sections(body_clean)
        title = heading.group("title").strip(" :-") or None

        if len(sections) == 1 and sections[0]["name"] is None:
            sections[0]["name"] = title

        units.append({
            "unit_number": _normalize_unit_number(heading.group("number")),
            "hours": _number_or_none(heading.group("hours")),
            "sections": sections,
        })

    return units


def parse_units(text):
    """Parse units for a single course block."""
    return extract_units(text)


def _normalize_unit_number(value):
    text = str(value).strip().upper()
    return str(int(text)) if text.isdigit() else text


def _number_or_none(value):
    if value is None:
        return None
    number = float(value)
    return int(number) if number.is_integer() else number


def parse_sections(body_clean):
    if not body_clean:
        return [{"name": None, "topics": []}]

    heading_matches = list(HEADING_PATTERN.finditer(body_clean))
    if heading_matches:
        sections = []
        for index, heading_match in enumerate(heading_matches):
            content_end = (
                heading_matches[index + 1].start()
                if index + 1 < len(heading_matches)
                else len(body_clean)
            )
            content = body_clean[heading_match.end():content_end].strip(" .;")
            sections.append({
                "name": heading_match.group(1).strip(),
                "topics": _split_topics(content),
            })
        return sections

    return [{"name": None, "topics": _split_topics(body_clean)}]


def _split_topics(content):
    return [
        topic.strip().strip(" .;")
        for topic in re.split(r"\s*[,;]\s*", content)
        if topic.strip().strip(" .;")
    ]
