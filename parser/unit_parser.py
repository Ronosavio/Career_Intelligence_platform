import re
from .utils import normalize_body

UNIT_PATTERN = re.compile(
    r"""
    ^\s*(?:(?:module|unit|chapter|paper)\s*(?:no\.?\s*)?[-:]?\s*
    (?P<named_number>[ivx]+|\d+)|(?P<bare_number>\d+)[.)])
    \s*(?:[:\-]\s*)?(?P<title>.*?)\s*$
    """,
    re.IGNORECASE | re.MULTILINE | re.VERBOSE,
)

UNIT_BOUNDARY_PATTERN = re.compile(
    r"""
    ^\s*(?:(?:module|unit|chapter|paper)\s*(?:no\.?\s*)?[-:]?\s*(?:[ivx]+|\d+)|\d+[.)])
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
        if heading.group("bare_number") and _inside_books_section(text, heading.start()):
            continue
        body_start = heading.end()
        next_heading = headings[index + 1] if index + 1 < len(headings) else None
        next_boundary = UNIT_BOUNDARY_PATTERN.search(text, body_start)
        candidates = [match.start() for match in (next_heading, next_boundary) if match]
        body_end = min(candidates) if candidates else len(text)

        body_clean = normalize_body(text[body_start:body_end])
        sections = parse_sections(body_clean)
        title, hours = _split_title_hours(heading.group("title"))

        if len(sections) == 1 and sections[0]["name"] is None:
            sections[0]["name"] = title

        units.append({
            "unit_number": _normalize_unit_number(
                heading.group("named_number") or heading.group("bare_number")
            ),
            "hours": hours,
            "sections": sections,
        })

    return units


def _split_title_hours(value):
    match = re.search(
        r"\s*[\[(]\s*(?P<hours>\d+(?:\.\d+)?)\s*(?:hrs?\.?|hours?)\s*[\])]\s*$",
        value or "",
        re.IGNORECASE,
    )
    if not match:
        return (value or "").strip(" :-") or None, None
    return value[:match.start()].strip(" :-") or None, _number_or_none(match.group("hours"))


def _inside_books_section(text, position):
    labels = list(re.finditer(
        r"^\s*(?:text\s*books?|textbooks?|reference\s*books?|references?|suggested\s*readings?)\s*:",
        text[:position],
        re.IGNORECASE | re.MULTILINE,
    ))
    if not labels:
        return False
    last_label = labels[-1]
    return not UNIT_BOUNDARY_PATTERN.search(text, last_label.end(), position)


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
